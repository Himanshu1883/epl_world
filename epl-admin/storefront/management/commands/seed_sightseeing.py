"""Source: https://tickets.eplworld.com/en/sightseeing-tickets (English guide only)."""
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cms.models import PageSection, SitePage
from cms.rich_text import sanitize_blog_html


class Command(BaseCommand):
    help = 'Preview the English sightseeing guide. Use --apply to create missing content.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--overwrite', action='store_true', help='Replace the existing guide body.')

    @transaction.atomic
    def handle(self, *args, **options):
        source = Path(__file__).resolve().parents[3] / 'cms/content/sightseeing_en.html'
        body = sanitize_blog_html(source.read_text(encoding='utf-8'))
        if body.count('<h2>') != 10 or body.count('<summary>') != 8 or body.count('<table>') != 4:
            raise CommandError('Incomplete sightseeing guide.')
        slug = 'sightseeing-tickets'
        if not options['apply']:
            self.stdout.write('Preview only. 10 sections, 4 tables, 8 FAQs. Use --apply to save.')
            return
        page, _ = SitePage.objects.select_for_update().get_or_create(
            slug=slug, defaults={'title': 'Sightseeing Tickets', 'page_type': SitePage.TYPE_CATEGORY_HUB,
                                 'is_published': True})
        if not page.is_published:
            raise CommandError('The existing sightseeing page is unpublished. Review it in the CMS.')
        section, created = PageSection.objects.get_or_create(
            page=page, key='guide-en', defaults={'body': body, 'is_visible': True})
        if not section.is_visible:
            raise CommandError('The existing guide is hidden. Review its visibility in the CMS.')
        if not created and section.body != body:
            if section.body.strip() and not options['overwrite']:
                self.stdout.write('Preserved existing guide. Use --apply --overwrite to replace it.')
                return
            section.body = body
            section.save(update_fields=['body', 'updated_at'])
        self.stdout.write('Sightseeing guide ready. Run python manage.py storefront_worker --once.')
