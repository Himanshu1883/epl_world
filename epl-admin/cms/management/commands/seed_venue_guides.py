"""Import the committed venue guide packs into existing editable CMS records."""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify
from api.models import Venue
from cms.models import SitePage, PageSection
from cms.public_cache import batch_public_cache_invalidation
from cms.slugs import unique_slug
from storefront.jobs import defer_rebuilds, publish_saved_changes
from storefront.venue_guides import build_venue_guide_from_files
from storefront.venue_copy import PREVIOUS_SEEDS, SEED_SOURCE, refresh_venue_copy


class Command(BaseCommand):
    help = 'Seed venue guides and optionally update old generated defaults, preserving editor changes.'

    def add_arguments(self, parser):
        parser.add_argument('--enrich-existing', action='store_true', help='Upgrade visible seeded guides, preserving edited text and media.')
        parser.add_argument('--apply', action='store_true', help='Save guides; without this flag preview additions.')
        parser.add_argument('--venue-id', action='append', dest='venue_ids', help='Limit to one or more catalogue venue IDs.')

    def handle(self, *args, **options):
        venues = Venue.objects.order_by('pk')
        if options['venue_ids']:
            venues = venues.filter(pk__in=options['venue_ids'])
            if venues.count() != len(set(options['venue_ids'])):
                raise CommandError('One or more venue IDs do not exist.')
        created = skipped = updated = 0
        # One invalidation batch for the import, not one rebuild per section.
        with batch_public_cache_invalidation(), defer_rebuilds():
            for venue in venues.iterator(chunk_size=50):
                with transaction.atomic():
                    # Serialize import of a venue, including concurrent command runs.
                    venue = Venue.objects.select_for_update().get(pk=venue.pk)
                    page = SitePage.objects.filter(extra__entity_kind='venue',
                        extra__catalog_id=str(venue.pk), extra__venue_view='detail').order_by('pk').first()
                    if page and not page.is_published:
                        skipped += 2
                        continue  # Never publish a page an administrator has hidden.
                    if page and options['enrich_existing']:
                        venue_slug = page.extra.get('venue_slug') or slugify(venue.name)
                        for section in page.sections.select_for_update().filter(is_visible=True, key__in=('venue-guide-en', 'venue-guide-ar')):
                            source = section.extra.get('seed_source')
                            if source not in PREVIOUS_SEEDS or not isinstance(section.extra.get('guide'), dict):
                                continue
                            locale = section.key.rsplit('-', 1)[-1]
                            data = {**section.extra['guide'], 'name': venue.name, 'summary': section.body}
                            enriched = refresh_venue_copy(data, venue, venue_slug, locale, source)
                            updated += 1
                            if options['apply']:
                                section.body = enriched.pop('summary')
                                section.extra = {**section.extra, 'guide': enriched, 'seed_source': SEED_SOURCE}
                                section.save(update_fields=['body', 'extra', 'updated_at'])
                    present = set(page.sections.values_list('key', flat=True)) if page else set()
                    locales = [locale for locale in ('en', 'ar') if 'venue-guide-' + locale not in present]
                    skipped += 2 - len(locales)
                    if not locales:
                        continue
                    if not options['apply']:
                        created += len(locales)
                        self.stdout.write(f'{venue.pk}: {venue.name} ({", ".join(locales)})')
                        continue
                    # Build before creating a page: an empty new page must not mask source sections.
                    guides = {locale: build_venue_guide_from_files(venue, locale) for locale in locales}
                    if page is None:
                        page = SitePage.objects.create(
                            slug=unique_slug(SitePage.objects.all(), 'venue-guide-' + venue.name),
                            title=venue.name, page_type=SitePage.TYPE_ENTITY_DETAIL,
                            extra={'entity_kind': 'venue', 'catalog_id': str(venue.pk), 'venue_view': 'detail'})
                    for locale, data in guides.items():
                        summary = data.pop('summary', '')
                        PageSection.objects.create(page=page, key='venue-guide-' + locale,
                            heading=f'{venue.name} — {locale.upper()} guide', body=summary,
                            sort_order=900 if locale == 'en' else 901,
                            extra={'guide': data, 'locale': locale, 'seed_source': SEED_SOURCE})
                        created += 1
        verb = 'Created' if options['apply'] else 'Would create'
        self.stdout.write(f'{verb} {created} localized guides; preserved {skipped} existing/hidden guides.')
        self.stdout.write(f'Enriched {updated} guides.' if options['apply'] else f'Would enrich {updated} guides.')
        if options['apply'] and (created or updated):
            if not publish_saved_changes():
                raise CommandError('Guides were saved, but cache publication is pending. Rerun storefront_worker --once to retry publication; do not reseed.')
