"""Database outbox: repeated writes coalesce into two bounded projections."""
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import json
import logging
from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import DatabaseError, transaction
from django.db.models import F
from django.db.models.signals import post_save, post_delete
from django.utils import timezone
from .models import PageSnapshot

KEYS = ('en/layout', 'en/home')
SNAPSHOT_LIMIT = 100_000


def snapshot_bytes(data):
    return json.dumps({'data': data}, cls=DjangoJSONEncoder, ensure_ascii=False, separators=(',', ':')).encode()


_deferred = ContextVar('storefront_deferred_rebuild', default=None)


@contextmanager
def defer_rebuilds():
    if _deferred.get() is not None:
        yield
        return
    pending = {'dirty': False}
    token = _deferred.set(pending)
    try:
        yield
    finally:
        _deferred.reset(token)
        if pending['dirty']:
            request_rebuild()


def request_rebuild(*, keys=KEYS, clear_discovery=True, **kwargs):
    """Queue snapshot rebuilds. clear_discovery=False only rebuilds: for the worker's clock-driven
    homepage refresh, where nothing was edited. Clearing 'discovery' empties every storefront route,
    breadcrumb and discovery entry at once, and doing that each minute caused a stampede (all
    visitors reloading from the API together) whenever the storefront's Redis cache was in use."""
    from cms.public_cache import public_read_active
    if public_read_active():  # a storefront read creating a missing entity page: see cms.public_cache._public_read
        return
    pending = _deferred.get()
    if pending is not None:
        pending['dirty'] = True
        return
    from .invalidation import enqueue_invalidation
    if clear_discovery:
        enqueue_invalidation('discovery')
    for key in keys:
        row, created = PageSnapshot.objects.get_or_create(key=key)
        if not created:
            PageSnapshot.objects.filter(pk=key).update(requested_revision=F('requested_revision') + 1)


def install_receivers():
    from api.models import Category, City, Event, Performer, Tournament, Venue
    from cms.models import EventLifecycle, LocaleString, SitePage, PageSection, SectionItem
    for model in (Category, City, Event, Performer, Tournament, Venue, EventLifecycle, LocaleString, SitePage, PageSection, SectionItem):
        for signal, label in ((post_save, 'save'), (post_delete, 'delete')):
            signal.connect(request_rebuild, sender=model, weak=False,
                dispatch_uid=f'storefront.{model._meta.label_lower}.{label}')


def rebuild_pending(*, wait=False, keys=KEYS, failures=None):
    from .builders import build
    completed = 0
    for key in keys:
        # Short queue with row locks: concurrent workers cannot publish out of order.
        # Writers wait for the bounded build, then request a subsequent revision.
        with transaction.atomic():
            row = PageSnapshot.objects.select_for_update(skip_locked=not wait).filter(
                key=key, requested_revision__gt=F('built_revision')).first()
            if row is None:
                continue
            try:
                with transaction.atomic():
                    body = snapshot_bytes(build(key))
                    if len(body) > SNAPSHOT_LIMIT:
                        raise ValueError('Storefront payload exceeds 100 KB budget')
            except Exception as exc:
                # Never persist exception text: upstream exceptions may contain secrets.
                row.error = type(exc).__name__
                row.save(update_fields=['error'])
                detail = f'key={key} type={row.error}'
                if isinstance(exc, DatabaseError) and exc.args and isinstance(exc.args[0], int):
                    detail += f' db_code={exc.args[0]}'
                source = 'unknown'
                trace = exc.__traceback__
                while trace:
                    module = trace.tb_frame.f_globals.get('__name__', '')
                    if module.startswith(('storefront.', 'cms.', 'api.')):
                        source = f'{module}:{trace.tb_lineno}'
                    trace = trace.tb_next
                logging.getLogger(__name__).error('Storefront build failed: %s source=%s', detail, source)
                if failures is not None:
                    failures.append(detail + ' source=' + source)
                continue
            changed = row.digest != hashlib.sha256(body).hexdigest()
            row.body = body
            row.digest = hashlib.sha256(body).hexdigest()
            row.built_revision = row.requested_revision
            row.built_at = timezone.now()
            row.error = ''
            row.save()
            from .invalidation import enqueue_invalidation
            if changed:
                enqueue_invalidation('snapshot:' + key.split('/')[1])
            if key == 'en/layout':
                enqueue_invalidation('discovery')
            completed += 1
    return completed


def publish_saved_changes():
    """Publish once after an admin save commits, then invalidate frontend tags.

    Reuse the bounded snapshot publisher: visitor requests never build the
    catalogue, and a publishing failure leaves the previous snapshot intact.
    """
    from .invalidation import deliver_pending
    from .models import CacheInvalidation
    try:
        # Covers bulk updates that bypass model signals as well as normal saves.
        request_rebuild()
        rebuild_pending(wait=True)
        deliver_pending()
        pending_builds = PageSnapshot.objects.filter(requested_revision__gt=F('built_revision')).exists()
        cache_push_active = settings.STOREFRONT_SHARED_CACHE_REQUIRED or (
            settings.STOREFRONT_REVALIDATE_URL and settings.STOREFRONT_REVALIDATE_SECRET
        )
        pending_delivery = cache_push_active and CacheInvalidation.objects.exclude(
            token=F('delivered_token')).exists()
        return not (pending_builds or pending_delivery)
    except Exception as exc:
        logging.getLogger(__name__).error('Admin storefront publication failed: type=%s', type(exc).__name__)
        return False
