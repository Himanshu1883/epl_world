"""Event details pages (GET /api/public/events/<slug>/) served as stored bytes.

Building an event page through the CMS serializer costs about 1.3 s of CPU, and the CMS response
cache it used to rely on is thrown away by every content change anywhere: an admin save, a catalog
sync, even the first visit to an event that creates its page. Each visit after such a change rebuilt
the page, the way 1boxV3 ran out of CPU.

Here a page is built once and kept in Redis as its final, slimmed JSON (only the fields the
storefront's details page reads):

- It is fresh while its own CMS page is unchanged (a per-page generation, bumped when that page,
  its sections or its cards are saved) and younger than FRESH_SECONDS, which bounds how stale
  fixture prices and catalog changes can be.
- Once it's stale, one request rebuilds it (a Redis lock) while every other request gets the
  stored copy immediately. Visitors never wait on a rebuild after the first build.
- Each process runs at most MAX_PARALLEL_BUILDS builds at once, so a crawler opening many new
  events can't take every worker thread.
"""
import json
import logging
import re
import threading
import time

from django.core.cache import caches
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_safe

logger = logging.getLogger(__name__)
cache = caches['storefront']

FRESH_SECONDS = 300
KEEP_SECONDS = 7 * 86400
MISSING_SECONDS = 60
LOCK_SECONDS = 60
FIRST_BUILD_WAIT_SECONDS = 8
MAX_PARALLEL_BUILDS = 2
_builds = threading.BoundedSemaphore(MAX_PARALLEL_BUILDS)

SLUG = re.compile(r'^[A-Za-z0-9_-]{1,200}$')
# Any cache failure (Redis down, timeouts) degrades to building without sharing, never a 500.
CACHE_ERRORS = (Exception,)

# What the storefront's details page reads (tixtransfer-v2 lib/event-page.ts); nothing else is kept.
EVENT_FIELDS = ('event_id', 'href', 'match_name', 'match_date', 'match_time', 'stadium_name',
                'tournament_name', 'city_name', 'country_name')
SECTION_FIELDS = ('key', 'heading', 'body', 'is_visible', 'sort_order', 'background_image_url')
ITEM_FIELDS = ('id', 'title', 'subtitle', 'body', 'href', 'image_url', 'is_visible', 'sort_order')
ITEM_EXTRA_FIELDS = ('price', 'request_ticket', 'match_date', 'date', 'venue')
# Seeded sections the storefront never shows.
SKIPPED_SECTIONS = {'reviews'}


def _entry_key(slug):
    return f'storefront:event-page:v1:{slug}'


def _generation_key(page_pk):
    return f'storefront:event-page-gen:v1:{page_pk}'


def _pick(value, fields):
    return {key: value[key] for key in fields if key in value} if isinstance(value, dict) else {}


def _rows(value):
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


def slim(data):
    """The CMS event page reduced to the fields the details page renders."""
    sections = []
    for section in _rows(data.get('sections')):
        if section.get('key') in SKIPPED_SECTIONS:
            continue
        slimmed = _pick(section, SECTION_FIELDS)
        layout = (section.get('extra') or {}).get('layout') if isinstance(section.get('extra'), dict) else None
        if layout:
            slimmed['extra'] = {'layout': layout}
        slimmed['items'] = [
            {**_pick(item, ITEM_FIELDS), 'extra': _pick(item.get('extra'), ITEM_EXTRA_FIELDS)}
            for item in _rows(section.get('items'))
        ]
        sections.append(slimmed)
    return {
        'title': data.get('title', ''),
        'event': _pick(data.get('event'), EVENT_FIELDS),
        'entity': _pick(data.get('entity'), ('bg_image',)),
        'seo': _pick(data.get('seo'), ('title', 'description')),
        'breadcrumbs': [_pick(crumb, ('href', 'label')) for crumb in _rows(data.get('breadcrumbs'))],
        'fixture_teams': [_pick(team, ('side', 'name')) for team in _rows(data.get('fixture_teams'))],
        'prices_updated_at': data.get('prices_updated_at'),
        'sections': sections,
    }


def _build(request, slug):
    """(page pk, body bytes), or (None, None) when there is no event page for this slug."""
    from cms.http import prepare_cms_payload
    from cms.pages.resolve import get_or_create_published_event_page
    from cms.public_cache import serialize_public_page
    page = get_or_create_published_event_page(slug)
    if page is None:
        return None, None
    from rest_framework.request import Request
    payload = serialize_public_page(page, locale='en', refresh_inventory=False)
    # The CMS pipeline reads DRF's query_params; the stored page is the unfiltered one.
    data = prepare_cms_payload(payload, Request(request), cache_slug=page.slug)
    body = json.dumps({'data': slim(data)}, cls=DjangoJSONEncoder, ensure_ascii=False,
                      separators=(',', ':')).encode()
    return page.pk, body


def _cache_get(key, default=None):
    try:
        return cache.get(key, default)
    except CACHE_ERRORS:
        return default


def _generation(page_pk):
    return _cache_get(_generation_key(page_pk), 0) if page_pk is not None else 0


def _is_fresh(entry):
    return (time.time() - entry['built'] < FRESH_SECONDS
            and entry['generation'] == _generation(entry['page']))


def _respond(entry):
    if entry['body'] is None:
        response = JsonResponse({'error': {'status_code': 404, 'message': 'Event page not found.',
                                           'details': {}}}, status=404)
    else:
        response = HttpResponse(entry['body'], content_type='application/json; charset=utf-8')
    response['Cache-Control'] = 'no-store'
    response['X-Content-Age'] = str(max(0, int(time.time() - entry['built'])))
    return response


def _busy():
    response = JsonResponse({'error': {'status_code': 503, 'message': 'Content is being prepared. '
                                       'Please try again shortly.', 'details': {}}}, status=503)
    response['Cache-Control'] = 'no-store'
    response['Retry-After'] = '2'
    return response


def _rebuild(request, slug, key, previous):
    """Build and store the page; None when this process is already at its build limit."""
    if not _builds.acquire(timeout=10):
        return None
    try:
        # The generation is read before building, so a save during the build leaves the result
        # stale rather than current. (A first build doesn't know its page yet: it reads it after.)
        started = time.time()
        known_page = previous['page'] if previous is not None else None
        generation = _generation(known_page) if known_page is not None else None
        page_pk, body = _build(request, slug)
        if generation is None or page_pk != known_page:
            generation = _generation(page_pk)
        entry = {'page': page_pk, 'generation': generation, 'built': started, 'body': body}
    finally:
        _builds.release()
    try:
        cache.set(key, entry, KEEP_SECONDS if body is not None else MISSING_SECONDS)
    except CACHE_ERRORS:
        logger.warning('Event page cache write failed for %s', slug)
    return entry


@require_safe
def event_page(request, slug):
    if not SLUG.match(slug):
        return _respond({'body': None, 'built': time.time()})
    # The storefront is English; the CMS pipeline reads the request's locale.
    request.locale = 'en'
    key = _entry_key(slug)
    entry = _cache_get(key)
    if entry is not None and _is_fresh(entry):
        return _respond(entry)
    lock = key + ':build'
    try:
        owner = cache.add(lock, 1, LOCK_SECONDS)
    except CACHE_ERRORS:
        owner = True  # Redis is down: build without sharing (still limited per process).
    if owner:
        try:
            built = _rebuild(request, slug, key, entry)
        except Exception:
            # Never send exception text: upstream errors may contain secrets.
            logger.exception('Event page build failed for %s', slug)
            built = None
        finally:
            try:
                cache.delete(lock)
            except CACHE_ERRORS:
                pass
        if built is not None:
            return _respond(built)
        return _respond(entry) if entry is not None else _busy()
    # Another request is rebuilding: serve the stored copy, or wait for the very first build.
    if entry is not None:
        return _respond(entry)
    deadline = time.monotonic() + FIRST_BUILD_WAIT_SECONDS
    while time.monotonic() < deadline:
        time.sleep(0.2)
        entry = _cache_get(key)
        if entry is not None:
            return _respond(entry)
    return _busy()


def _bump_page(page):
    if page is None or page.pk is None or (page.extra or {}).get('entity_kind') != 'event':
        return
    key = _generation_key(page.pk)

    def bump():
        try:
            cache.set(key, time.time_ns(), None)
        except CACHE_ERRORS:
            logger.warning('Event page generation bump failed for page %s', page.pk)
    transaction.on_commit(bump)


def _on_change(sender, instance, **kwargs):
    from cms.cache_invalidation import _page_of
    try:
        _bump_page(_page_of(instance))
    except Exception:  # A cache bump must never break a save.
        logger.exception('Event page generation bump failed')


def install_receivers():
    from cms.models import PageSection, SectionItem, SitePage
    for model in (SitePage, PageSection, SectionItem):
        for signal, label in ((post_save, 'save'), (post_delete, 'delete')):
            signal.connect(_on_change, sender=model, weak=False,
                           dispatch_uid=f'storefront.event_pages.{model._meta.label_lower}.{label}')
