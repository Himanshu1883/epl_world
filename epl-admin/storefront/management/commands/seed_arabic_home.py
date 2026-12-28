from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from django.utils import timezone

from cms.models import LocaleString
from storefront.arabic_home import SCOPE, parse_translations, seed_identity, translations
from storefront.jobs import request_rebuild, rebuild_pending
from storefront.models import PageSnapshot, CacheInvalidation
from storefront.invalidation import enqueue_invalidation, deliver_pending


class Command(BaseCommand):
    help = 'Preview Arabic homepage translations. --apply adds missing rows, preserving editorial changes.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--overwrite', action='store_true', help='Replace existing translations for bundled keys.')

    @transaction.atomic
    def handle(self, *args, **options):
        values = translations(warn=self.stderr.write)
        rows = LocaleString.objects.filter(**SCOPE)
        if options['apply']:
            rows = rows.select_for_update()
        existing = {r.object_id: r for r in rows}
        by_identity = {seed_identity(key): row for key, row in existing.items()}
        create, update = [], []
        for key, value in values.items():
            row = existing.get(key) or by_identity.get(seed_identity(key))
            if row is None:
                create.append(LocaleString(**SCOPE, object_id=key, value=value))
            elif row.value != value and options['overwrite']:
                row.value = value
                row.updated_at = timezone.now()
                update.append(row)
        if options['apply'] and (create or update):
            try:
                with transaction.atomic():
                    LocaleString.objects.bulk_create(create, batch_size=250)
            except IntegrityError as exc:
                # MySQL collations can equate additional spellings. Roll back the
                # entire batch first, then let the unique index match each row.
                if exc.args[0] != 1062 or 'uniq_cms_locale_string' not in str(exc):
                    raise
                inserted = []
                for item in create:
                    row, added = LocaleString.objects.get_or_create(
                        **SCOPE, object_id=item.object_id, defaults={'value': item.value})
                    if added:
                        inserted.append(row)
                    elif options['overwrite'] and row.value != item.value:
                        row.value = item.value
                        row.updated_at = timezone.now()
                        update.append(row)
                create = inserted
            LocaleString.objects.bulk_update(update, ['value', 'updated_at'], batch_size=250)
        if options['apply']:
            # Repair stale layouts even when a previous run already saved all rows.
            request_rebuild(keys=('en/layout',))
            transaction.on_commit(self.publish)
        else:
            self.stdout.write('Preview only. Run python manage.py seed_arabic_home --apply to save and publish.')
        mode = 'Applied' if options['apply'] else 'Dry run'
        self.stdout.write(f'{mode}: {len(create)} new, {len(update)} updated, '
                          f'{len(values)-len(create)-len(update)} preserved.')

    def publish(self):
        rebuild_pending(wait=True, keys=('en/layout',))
        layout = PageSnapshot.objects.get(key='en/layout')
        if layout.error or layout.built_revision < layout.requested_revision:
            raise CommandError(f'Translations saved but layout publication failed: {layout.error or "pending"}')
        # A retry must also invalidate a previously cached English layout.
        tag = 'snapshot:layout'
        enqueue_invalidation(tag)
        deliver_pending()
        row = CacheInvalidation.objects.filter(tag=tag).first()
        if row and row.token != row.delivered_token:
            self.stderr.write(self.style.WARNING(
                'Layout built. Cache refresh pending. Check STOREFRONT_REVALIDATE_URL and '
                'STOREFRONT_REVALIDATE_SECRET, then run python manage.py storefront_worker --once.'))
        else:
            self.stdout.write(self.style.SUCCESS('Arabic homepage layout published. Refresh /ar.'))
