"""Publish the shared Arabic catalogue dictionary and missing football articles."""
import json
from pathlib import Path

from django.core.management import BaseCommand, CommandError, call_command
from django.db import transaction
from django.utils.html import strip_tags

from cms.bilingual import EXTRA_TRANSLATION, decode_extra, path_key
from cms.i18n import CMS_PAGE_SECTION
from cms.models import LocaleString, PageSection, SitePage
from cms.rich_text import sanitize_blog_html

ROOT = Path(__file__).resolve().parents[3] / 'cms'
HTML = path_key(('body_html',))


def football_articles():
    articles = {}
    for slug in ('serie-a-tickets', 'ligue1-tickets'):
        articles[slug] = (ROOT / 'locale_data/ar' / f'{slug}.html').read_text(encoding='utf-8')
    source = json.loads((ROOT / 'content/tixtransfer_tournaments.json').read_text(encoding='utf-8'))
    for tournament in source['tournaments']:
        slug = tournament['slug']
        if slug in ('champions-league-tickets', 'premier-league-tickets'):
            articles[slug] = tournament['locales']['ar']['html']
    return {slug: sanitize_blog_html(html) for slug, html in articles.items()}


class Command(BaseCommand):
    help = 'Add missing Arabic football translations without replacing CMS edits. Preview unless --apply is given.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    @transaction.atomic
    def handle(self, *args, **options):
        apply = options['apply']
        articles = football_articles()
        sections = PageSection.objects.filter(
            key='reference-article', page__page_type=SitePage.TYPE_ENTITY_DETAIL,
            page__extra__entity_kind='tournament',
        ).select_related('page')
        count = 0
        for section in sections:
            page = section.page
            extra = page.extra or {}
            slug = ((extra.get('tournament_source_import') or {}).get('slug')
                    or extra.get('storefront_slug') or page.slug)
            html = articles.get(slug)
            if not html or not (section.extra or {}).get('body_html'):
                continue
            key = dict(object_type=CMS_PAGE_SECTION, object_id=str(section.pk), locale='ar')
            existing = LocaleString.objects.select_for_update().filter(**key, field_name=EXTRA_TRANSLATION).first()
            overrides = decode_extra(existing.value if existing else '')
            if HTML in overrides:
                continue
            if existing and existing.value and not overrides and existing.value.strip() != '{}':
                raise CommandError(f'Check the existing Arabic extra fields for {slug} before seeding.')
            count += 1
            self.stdout.write(slug)
            if apply:
                overrides[HTML] = html
                LocaleString.objects.update_or_create(**key, field_name=EXTRA_TRANSLATION,
                    defaults={'value': json.dumps(overrides, ensure_ascii=False)})
                LocaleString.objects.get_or_create(**key, field_name='body',
                    defaults={'value': strip_tags(html)})
        self.stdout.write(f'Arabic football articles: {count} {"added" if apply else "to add"}')
        # The shared names are published via the same layout and invalidation path as the navbar.
        call_command('seed_arabic_home', apply=apply, stdout=self.stdout, stderr=self.stderr)
