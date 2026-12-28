"""Seed original English and Arabic copy for each routable city."""
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cms.models import SitePage
from cms.public_cache import batch_public_cache_invalidation
from cms.slugs import unique_slug
from storefront.city_guides import city_pages, editorial, refresh_city_copy
from storefront.jobs import defer_rebuilds, publish_saved_changes
from storefront.models import GuideEntry


class Command(BaseCommand):
    help = 'Create city guides and add missing editorial fields to existing translations.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Save changes; the default is a preview.')
        parser.add_argument('--include-venues', action='store_true', help='Also run the venue guide seed with enrichment.')

    def handle(self, *args, **options):
        apply = options['apply']
        created = enriched = 0
        with batch_public_cache_invalidation(), defer_rebuilds():
            paths = GuideEntry.objects.filter(kind='cities').order_by('path').values_list('pk', flat=True)
            for path in paths.iterator(chunk_size=100):
                with transaction.atomic():
                    city = GuideEntry.objects.select_for_update().filter(pk=path, kind='cities').first()
                    if city is None:
                        continue
                    page = city_pages(city).order_by('pk').first()
                    if page and not page.is_published:
                        continue
                    if not page and apply:
                        page = SitePage.objects.create(
                            slug=unique_slug(SitePage.objects.all(), 'city-guide-' + city.name),
                            title=city.name, page_type=SitePage.TYPE_ENTITY_DETAIL,
                            extra={'entity_kind': 'city', 'guide_path': path})
                    existing = {section.key: section for section in page.sections.select_for_update()} if page else {}
                    for locale in ('en', 'ar'):
                        key = 'city-guide-' + locale
                        data = editorial(city, locale)
                        overview = data.pop('overview')
                        section = existing.get(key)
                        if section:
                            if not section.is_visible:
                                continue
                            guide = section.extra.get('guide', {})
                            refreshed = refresh_city_copy(city, locale, guide, data)
                            if refreshed != guide:
                                enriched += 1
                                if apply:
                                    section.extra = {**section.extra, 'guide': refreshed}
                                    section.save(update_fields=['extra', 'updated_at'])
                            continue
                        created += 1
                        if apply:
                            page.sections.create(key=key, heading=city.name, body=overview,
                                                 sort_order=900 if locale == 'en' else 901,
                                                 extra={'guide': data, 'locale': locale})
        self.stdout.write(f'{"Created" if apply else "Would create"} {created} localized city guides. '
                          f'{"Enriched" if apply else "Would enrich"} {enriched}.')
        if (created or enriched) and apply and not publish_saved_changes():
            raise CommandError('City guides saved; cache publication pending. Run storefront_worker --once and retry.')
        if options['include_venues']:
            call_command('seed_venue_guides', apply=apply, enrich_existing=True, stdout=self.stdout)
