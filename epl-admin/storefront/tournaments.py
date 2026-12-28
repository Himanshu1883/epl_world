"""Read-only tournament template projection over existing editable CMS rows."""
from copy import deepcopy
from bs4 import BeautifulSoup
import re
from functools import lru_cache
import json
from pathlib import Path
from cms.supplier_media import hosted_supplier_image
from django.db.models import Count, Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from api.models import Tournament, Performer
from cms.models import SitePage
from cms.i18n import CMS_PAGE_SECTION, CMS_SITE_PAGE, CMS_SECTION_ITEM, fetch_translation_map, localized_field, localize_section
from cms.rich_text import sanitize_blog_html
from cms.services import serialize_section
from cms.bilingual import EXTRA_TRANSLATION, decode_extra, path_key
from cms.pages.manual_breadcrumbs import manual_breadcrumbs
from .models import GuideEntry
from .routing import route_index


# Domestic competitions only: cup participation does not establish a club's league.
DOMESTIC_LEAGUES = {
    'premier-league', 'serie-a', 'la-liga', 'bundesliga', 'ligue1', 'liga-portugal', 'super-lig',
}


@lru_cache(maxsize=1)
def reference_rosters():
    source = Path(__file__).resolve().parents[1] / 'cms/content/tixtransfer_tournaments.json'
    rows = json.loads(source.read_text(encoding='utf-8'))['tournaments']
    return {row['slug']: row['locales'] for row in rows if row['locales'].get('en', {}).get('teams')}


def roster_cards(rows, routes):
    cards = []
    for row in rows:
        route = routes.get(row['href'].strip('/').removeprefix('en/'))
        target = route['target'] if route and route['target'].startswith('clubs/') else ''
        cards.append({'name': row['name'], 'path': target or row['href'], 'detail': '',
                      'href': route['canonical'] if target else '', 'image': hosted_supplier_image(row['image'])})
    return cards


@api_view(['GET'])
@permission_classes([AllowAny])
def tournament_content(request, slug, kind="competitions"):
    if len(slug) > 300:
        raise NotFound()
    locale = request.query_params.get('locale', 'en')
    if locale not in ('en', 'ar'):
        raise ValidationError('Unsupported locale')
    route = route_index().get(slug)
    if not route or not route['target'].startswith(kind + '/'):
        raise NotFound()
    guide = GuideEntry.objects.filter(pk=route['target']).first()
    model = Tournament if kind == 'competitions' else Performer
    tournament = model.objects.filter(pk=guide.source_id).first() if guide else None
    entity_kind = 'tournament' if kind == 'competitions' else 'team'
    if tournament is None:
        raise NotFound()
    page = SitePage.objects.filter(page_type=SitePage.TYPE_ENTITY_DETAIL, extra__entity_kind=entity_kind).filter(
        Q(extra__catalog_id=str(tournament.pk)) | Q(extra__entity_id=str(tournament.pk))).first()
    if page and not page.is_published:
        raise NotFound()
    from cms.arabic_competition_guides import arabic_competition_guides
    guide_html = arabic_competition_guides().get(slug, '') if locale == 'ar' and kind == 'competitions' else ''
    sections = list(page.sections.filter(is_visible=True).prefetch_related('items').order_by('sort_order', 'pk')) if page else []
    translations = fetch_translation_map(CMS_PAGE_SECTION, [str(s.pk) for s in sections], locale)
    translations.update(fetch_translation_map(CMS_SECTION_ITEM, [str(i.pk) for s in sections for i in s.items.all()], locale))
    serialized = []
    for section in sections:
        # No page argument: editorial serialization must not build the entire fixture catalog.
        payload = serialize_section(section, admin_preview=True)
        payload['extra']['body_html'] = (section.extra or {}).get('body_html', '')
        if (section.extra or {}).get('blocks'):
            payload['extra']['blocks'] = deepcopy(section.extra['blocks'])
        payload = localize_section(payload, locale, cms_translations=translations)
        payload['extra']['body_html'] = sanitize_blog_html(payload['extra'].get('body_html', ''))
        payload['content_locale'] = locale
        if locale == 'ar' and section.key == 'reference-article':
            # Translate standalone step captions, leaving HTML attributes and links intact.
            payload['extra']['body_html'] = re.sub(
                r'(?<=>)\s*Step\s*(\d+)\s*(?=<)', r'الخطوة \1',
                payload['extra']['body_html'], flags=re.I,
            )
        if section.key == 'reference-article' and locale == 'ar':
            translated = decode_extra(translations.get((CMS_PAGE_SECTION, str(section.pk), EXTRA_TRANSLATION)))
            if not translated.get(path_key(('body_html',))):
                payload['content_locale'] = 'en'
                if guide_html:
                    payload.update(body='', content_locale='ar')
                    payload['extra'].pop('blocks', None)
                    payload['extra']['body_html'] = guide_html
        for block in payload['extra'].get('blocks', []):
            if isinstance(block, dict) and block.get('html'):
                block['html'] = sanitize_blog_html(block['html'])
        html = payload['extra']['body_html']
        if html:
            article_html = BeautifulSoup(html, 'html.parser')
            if slug in ('ligue1-tickets', 'ligue-1-tickets') and '1boxoffice' in html.casefold():
                for link in article_html.select('a[href]'):
                    if '1boxoffice.com' in link['href'].casefold():
                        link.unwrap()
                for text in article_html.find_all(string=re.compile('1boxoffice', re.I)):
                    if text.parent:
                        # Remove seller-specific claims along with the brand name.
                        paragraph = text.find_parent(['p', 'li'])
                        if paragraph:
                            paragraph.decompose()
                        else:
                            text.extract()
                payload['extra'].pop('blocks', None)
                payload['body'] = article_html.get_text(' ', strip=True)
            parent_level = 2 if payload.get('heading') else 1
            hierarchy = []
            for heading_node in article_html.find_all(re.compile(r'^h[2-6]$')):
                original = int(heading_node.name[1])
                while hierarchy and hierarchy[-1] >= original:
                    hierarchy.pop()
                hierarchy.append(original)
                heading_node.name = f'h{min(6, parent_level + len(hierarchy))}'
            payload['extra']['body_html'] = str(article_html)
        serialized.append(payload)
    hero = next((s for s in serialized if s['key'] == 'hero'), {})
    article = next((s for s in serialized if s['key'] == 'reference-article'), None)
    # Imported source article is the single complete editorial source. Existing
    # admin sections remain available until a seed is imported.
    catalog_keys = {'hero', 'upcoming-events', 'featured-fixtures', 'browse-teams', 'reference-teams', 'stats', 'reviews', 'popular-competitions', 'related-competitions'}
    has_reference = page and page.sections.filter(key='reference-article').exists()
    editorial = (([article] if article else []) + [s for s in serialized if s['key'].startswith('editorial-')]) if has_reference else [s for s in serialized if s['key'] not in catalog_keys]
    if guide_html and not has_reference and not editorial:
        editorial.append({'key': 'reference-article', 'heading': '', 'body': '', 'content_locale': 'ar',
                          'extra': {'body_html': guide_html}, 'items': []})
    roster = next((s for s in serialized if s['key'] == 'reference-teams'), None)
    events_section = next((s for s in serialized if s['key'] == 'upcoming-events'), {})
    teams_section = roster or next((s for s in serialized if s['key'] == 'browse-teams'), {})
    teams = None
    if page and page.sections.filter(key='reference-teams').exists():
        teams = roster_cards([{'name': item['title'], 'href': item.get('href', ''),
                               'image': item.get('image_url', '')} for item in (roster or {}).get('items', [])], route_index())
    league_name = ''
    references = reference_rosters()
    roster_slug = slug
    if kind == 'clubs':
        roster_slug = next((key for key, languages in references.items()
                            if key.removesuffix('-tickets') in DOMESTIC_LEAGUES and
                            any(team['slug'] == slug or team['name'].casefold() == guide.name.casefold()
                                for team in languages['en']['teams'])), '')
    reference = references.get(roster_slug) or references.get(roster_slug.replace('ligue-1', 'ligue1'))
    if reference and (teams is None or kind == 'clubs'):
        local = reference.get(locale) or reference['en']
        rows = local.get('teams') or reference['en']['teams']
        teams = roster_cards(rows, route_index())
        if kind == 'clubs':
            league_name = local['title'].removesuffix(' Tickets').replace('تذاكر', '').strip()
    if kind == 'clubs' and not teams:
        # Clubs outside the reference leagues use the competition most represented
        # in their upcoming fixtures. Label the roster with that competition's name.
        from .discovery import filtered_events
        from .guides import entry
        fixtures = filtered_events(guide)
        competition_ids = list(fixtures.exclude(tournament_id=None).values('tournament_id').annotate(
            matches=Count('pk')).order_by('-matches', 'tournament_id').values_list('tournament_id', flat=True))
        competitions = {row.source_id: row for row in GuideEntry.objects.filter(
            kind='competitions', source_id__in=competition_ids)}
        competition = next((competitions[key] for key in competition_ids if key in competitions), None)
        if competition:
            ids = set()
            for pair in filtered_events(competition).values_list('performer_a_id', 'performer_b_id', 'team_id_a', 'team_id_b'):
                ids.update(value for value in pair if value)
            clubs = GuideEntry.objects.filter(kind='clubs', source_id__in=ids).order_by('name', 'path')
            routes = route_index()
            teams = [{**entry(club), 'href': routes[club.path]['canonical']} for club in clubs if club.path in routes]
            league_name = competition.name
    page_translations = fetch_translation_map(CMS_SITE_PAGE, [str(page.pk)], locale) if page else {}
    def page_text(field, fallback):
        return localized_field(getattr(page, field, '') or fallback, locale, extra=page.extra if page else {},
            field=field, translations=page_translations, object_type=CMS_SITE_PAGE, object_id=str(page.pk) if page else None)
    base_name = tournament.tournament_name if kind == 'competitions' else tournament.name
    name_field = 'tournament_name' if kind == 'competitions' else 'name'
    object_type = 'api.tournament' if kind == 'competitions' else 'api.performer'
    name = localized_field(base_name, locale, field=name_field,
        translations=fetch_translation_map(object_type, [str(tournament.pk)], locale),
        object_type=object_type, object_id=str(tournament.pk))
    def heading(value, kind):
        defaults = {'events': {'', 'Upcoming events', 'المباريات القادمة'},
                    'teams': {'', 'Tournament teams', 'فرق البطولة'}}
        if value in defaults[kind]:
            return (f'فعاليات {name} القادمة' if kind == 'events' else f'فرق {name}') if locale == 'ar' else (
                f'Upcoming {name} events' if kind == 'events' else f'{name} teams')
        return value.replace('{tournament}', name)
    hero_title = hero.get('heading') or page_text('title', base_name)
    if hero_title.strip().casefold() in ("tickets", "تذاكر"):
        hero_title = f"{name} Tickets" if locale == "en" else f"تذاكر {name}"
    elif not any(label and label.casefold() in hero_title.casefold() for label in (name, base_name)):
        hero_title = name or base_name
    next_match = None
    from .discovery import cached_listing_overview, filtered_events
    events = filtered_events(guide)
    overview = cached_listing_overview(events, guide, guide.path)
    if kind == 'competitions':
        from cms.event_lifecycle import effective_start
        from cms.module_copy import event_timezone
        from django.utils import timezone
        upcoming = events.filter(lifecycle_start__gte=timezone.now()).exclude(seo_lifecycle__status__in=['cancelled', 'postponed']).order_by('lifecycle_start', 'pk').first()
        if upcoming:
            start = effective_start(upcoming)
            zone = event_timezone(upcoming)
            local = start.astimezone(zone) if zone else start
            next_match = {'competition': name, 'name': upcoming.match_name, 'date': local.strftime('%d/%m/%Y'),
                          'venue': upcoming.stadium_name, 'city': upcoming.city_name, 'country': upcoming.country_name}
    response = Response({'data': {
        'next_match': next_match,
        'total_tickets': overview['tickets'],
        'total_tickets_as_of': overview['tickets_as_of'],
        'category': tournament.category_name if kind == 'competitions' else (tournament.categories.order_by('pk').values_list('name', flat=True).first() or ''), 'path': guide.path, 'canonical': route['canonical'].replace('/en/', f'/{locale}/', 1),
        'locale': locale, 'title': hero_title,
        'intro': hero.get('body', ''), 'image': hero.get('background_image_url') or tournament.bg_image,
        'seo_title': page_text('seo_title', base_name),
        'seo_description': page_text('seo_description', ''),
        'sections': editorial, 'teams': teams, 'cms_page_id': page.pk if page else None,
        'breadcrumbs': manual_breadcrumbs(page, locale) if page else None,
        'events_heading': heading(events_section.get('heading', ''), 'events'),
        'teams_heading': heading(teams_section.get('heading', ''), 'teams') if not league_name else (
            f'أندية {league_name}' if locale == 'ar' else f'{league_name} clubs'),
    }})
    response['Cache-Control'] = 'no-store'
    return response
