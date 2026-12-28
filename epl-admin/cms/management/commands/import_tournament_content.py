"""Import the scraped EN/AR articles into existing tournament CMS editors."""
from __future__ import annotations

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from cms.models import LocaleString, PageSection, SectionItem, SitePage
from cms.i18n import CMS_PAGE_SECTION, CMS_SITE_PAGE, CMS_SECTION_ITEM
from cms.bilingual import EXTRA_TRANSLATION, path_key
from cms.pages.tournament_slug import resolve_tournament
from cms.rich_text import sanitize_blog_html
from cms.public_cache import batch_public_cache_invalidation
from storefront.jobs import defer_rebuilds
from storefront.models import GuideEntry
from storefront.routing import route_index
from api.models import Tournament


class Command(BaseCommand):
    help = 'Preview a tournament editorial import. Use --apply to write; existing imported articles are preserved unless --overwrite is supplied.'

    def add_arguments(self, parser):
        parser.add_argument('--file', type=Path, default=Path(__file__).resolve().parents[2] / 'content/tixtransfer_tournaments.json')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--overwrite', action='store_true')
        parser.add_argument('--slug', action='append', help='Import only this source slug (repeatable).')
        parser.add_argument('--mapping', type=Path, help='Optional JSON object mapping source slugs to existing tournament IDs.')

    @defer_rebuilds()
    @batch_public_cache_invalidation()
    def handle(self, *args, **options):
        try:
            seed = json.loads(options['file'].read_text())
            mapping = json.loads(options['mapping'].read_text()) if options['mapping'] else {}
        except (OSError, ValueError) as exc:
            raise CommandError(str(exc)) from exc
        if seed.get('version') != 1 or not isinstance(seed.get('tournaments'), list):
            raise CommandError('Unsupported seed format')
        routes = route_index()
        matched = skipped = 0
        for record in seed['tournaments']:
            slug = record['slug']
            if options['slug'] and slug not in options['slug']:
                continue
            en = record['locales'].get('en')
            ar = record['locales'].get('ar')
            if not en:
                self.stdout.write(f'SKIP {slug}: no English source article')
                skipped += 1
                continue
            tournament = Tournament.objects.filter(pk=str(mapping[slug])).first() if slug in mapping else None
            route = routes.get(slug)
            if tournament is None and route and route['target'].startswith('competitions/'):
                guide = GuideEntry.objects.filter(pk=route['target']).first()
                tournament = Tournament.objects.filter(pk=guide.source_id).first() if guide else None
            tournament = tournament or resolve_tournament(slug)
            if tournament is None:
                self.stdout.write(f'UNMATCHED {slug}: add its existing tournament ID to --mapping')
                skipped += 1
                continue
            page = SitePage.objects.filter(page_type=SitePage.TYPE_ENTITY_DETAIL, extra__entity_kind='tournament').filter(
                Q(extra__catalog_id=str(tournament.pk)) | Q(extra__entity_id=str(tournament.pk))).first()
            if page and ((page.extra or {}).get('tournament_source_import') or page.sections.filter(key='reference-article').exists()) and not options['overwrite']:
                self.stdout.write(f'PRESERVED {slug}: article already exists')
                skipped += 1
                continue
            matched += 1
            self.stdout.write(f'{"IMPORT" if options["apply"] else "PREVIEW"} {slug} -> {tournament.pk} ({"en,ar" if ar else "en; Arabic source unavailable"})')
            if not options['apply']:
                continue
            with transaction.atomic():
                if page is None:
                    if SitePage.objects.filter(slug=slug).exists():
                        raise CommandError(f'{slug}: CMS slug belongs to another page; nothing overwritten')
                    page = SitePage.objects.create(slug=slug, title=en['title'], page_type=SitePage.TYPE_ENTITY_DETAIL,
                        extra={'entity_kind': 'tournament', 'catalog_id': str(tournament.pk),
                               'storefront_slug': slug, 'storefront_template': 'tournament-v1', 'strict_tournament_content': True})
                page.seo_title = en.get('seo_title', '')
                page.seo_description = en.get('seo_description', '')
                page.extra = {**(page.extra or {}), 'tournament_source_import': {
                    'slug': slug, 'scraped_at': seed.get('scraped_at', ''),
                    'article_locales': [lang for lang, value in record['locales'].items() if value.get('html')]}}
                page.save(update_fields=['seo_title', 'seo_description', 'extra', 'updated_at'])
                hero, created = PageSection.objects.get_or_create(page=page, key='hero', defaults={
                    'heading': en['title'], 'sort_order': 0, 'extra': {'template_key': 'hero'}})
                if options['overwrite']:
                    hero.heading = en['title']
                    hero.save(update_fields=['heading', 'updated_at'])
                article = None
                if en.get('html'):
                    article, _ = PageSection.objects.update_or_create(page=page, key='reference-article', defaults={
                        'heading': '', 'body': en['text'], 'sort_order': 100,
                        'extra': {'template_key': 'reference-article', 'source': 'cms', 'layout': 'rich_text',
                                  'body_html': sanitize_blog_html(en['html']), 'source_url': en['source_url'],
                                  'source_sha256': en['sha256'], 'scraped_at': seed.get('scraped_at', '')}})
                roster, _ = PageSection.objects.get_or_create(page=page, key='reference-teams', defaults={
                    'heading': 'Tournament teams', 'sort_order': 50, 'extra': {'source': 'cms'}})
                events_section, _ = PageSection.objects.get_or_create(page=page, key='upcoming-events', defaults={
                    'heading': 'Upcoming events', 'sort_order': 20, 'extra': {'source': 'catalog', 'template_key': 'upcoming-events'}})
                arabic_teams = {t['slug']: t for t in (ar or {}).get('teams', [])}
                for index, team in enumerate(en.get('teams', [])):
                    card, created = SectionItem.objects.get_or_create(section=roster, href=team['href'], defaults={
                        'title': team['name'], 'image_url': team['image'], 'sort_order': index})
                    if options['overwrite'] and not created:
                        card.title, card.image_url, card.sort_order = team['name'], team['image'], index
                        card.save(update_fields=['title', 'image_url', 'sort_order', 'updated_at'])
                    if team['slug'] in arabic_teams:
                        LocaleString.objects.update_or_create(object_type=CMS_SECTION_ITEM, object_id=str(card.pk),
                            field_name='title', locale='ar', defaults={'value': arabic_teams[team['slug']]['name']})
                if ar:
                    def translation(kind, obj, field, value):
                        LocaleString.objects.update_or_create(object_type=kind, object_id=str(obj.pk),
                            field_name=field, locale='ar', defaults={'value': value})
                    for field in ('title', 'seo_title', 'seo_description'):
                        translation(CMS_SITE_PAGE, page, field, ar.get(field, ''))
                    translation(CMS_PAGE_SECTION, hero, 'heading', ar['title'])
                    translation(CMS_PAGE_SECTION, roster, 'heading', 'فرق البطولة')
                    translation(CMS_PAGE_SECTION, events_section, 'heading', 'المباريات القادمة')
                    if article and ar.get('html'):
                        translation(CMS_PAGE_SECTION, article, 'body', ar['text'])
                        translation(CMS_PAGE_SECTION, article, EXTRA_TRANSLATION,
                            json.dumps({path_key(('body_html',)): sanitize_blog_html(ar['html'])}, ensure_ascii=False))
        self.stdout.write(self.style.SUCCESS(f'{matched} {"imported" if options["apply"] else "ready"}; {skipped} skipped. Catalog events and credentials were not changed.'))
