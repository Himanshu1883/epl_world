"""Read-only public URL lookup, cached by catalog revision; never changes catalog rows."""
from collections import Counter
import re
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit, unquote
from django.core.cache import caches
from redis.exceptions import RedisError
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from .models import GuideEntry, PageSnapshot, EventPublicId
from .projection_cache import read_projection
from .guides import route_slug
from .public_slugs import canonicalize, without_years

REFERENCE_ROUTES = json.loads(Path(__file__).with_name('reference_urls.json').read_text())['routes']

DIRECTORIES = {'events':'advance-search','competitions':'tournament-tickets','clubs':'teams',
    'artists':'concerts-tickets','sports':'sports-tickets','cities':'city','venues':'stadiums'}

def local_path(value):
    parts = urlsplit(value or '')
    if parts.netloc and parts.hostname not in ('tickets.eplworld.com','eplworld.com','1boxoffice.com','www.1boxoffice.com'):
        return ''
    path = unquote(parts.path).strip('/')
    if path.startswith('en/'): path=path[3:]
    return path if path and '..' not in path.split('/') and not path.startswith(('api/','admin/')) else ''

def route_index(*, cached_only=False):
    revisions=list(PageSnapshot.objects.order_by('key').values_list('key','requested_revision','built_revision'))
    key='public-routes:v23:'+hashlib.sha256(repr(revisions).encode()).hexdigest()
    cache=caches['storefront']
    index = read_projection(cache, key, cached_only=cached_only)
    if index is None and cached_only:
        return {}
    if index is None:
        index=build_route_index()
        # Resolve the same links visitors see, including edits published before
        # aliases were supported. Never expose drafts or rebuild home on a read.
        home = PageSnapshot.objects.filter(pk='en/home').values_list('body', flat=True).first()
        if home:
            sections = json.loads(bytes(home))['data'].get('sections', {})
            index.update(homepage_aliases(sections, index))
        try: cache.set(key,index,timeout=300)
        except (RedisError,OSError): pass
    return index

def build_route_index():
    from api.models import Event, Performer, Tournament, Category
    from cms.pages.entity_storefront_href import resolve_team_storefront_href, resolve_tournament_storefront_href
    from cms.pages.event_slug import event_storefront_slug
    from cms.slugs import storefront_slugify
    from cms.event_lifecycle import upcoming_events
    rows={}
    def add(path,target,kind,canonical):
        if path: rows.setdefault(path,{'target':target,'kind':kind,'canonical':'/en/'+canonical})
    for target,path in DIRECTORIES.items():
        add(path,target,'directory',path);add(target,target,'directory',path)
    rows['concert-tickets'] = {'target': 'events', 'kind': 'directory',
                              'canonical': '/en/concert-tickets', 'category': 'concerts'}
    performers=Performer.objects.only('pk', 'name', 'storefront_href').in_bulk()
    tournaments=Tournament.objects.select_related('category').in_bulk()
    categories=Category.objects.in_bulk()
    # Reserve performer aliases before assigning event slugs. Do not classify
    # comedy shows as concerts, which would change their booking URLs.
    from .taxonomy import COMEDY_CATEGORIES, comedy_performer_ids
    comedy_ids = {pk for pk, category in categories.items()
                  if category.name.casefold() in COMEDY_CATEGORIES}
    comedy_ids.update(pk for pk, category in categories.items() if category.parent_id in comedy_ids)
    comedians = set(Performer.objects.filter(categories__in=comedy_ids).values_list(
        'pk', flat=True)) if comedy_ids else set()
    comedians.update(comedy_performer_ids())
    artist_paths = {}
    competition_guides = {}
    for guide in GuideEntry.objects.order_by('kind','path'):
        stem=guide.path.split('/',1)[1]
        if guide.kind=='competitions':
            competition_guides[guide.source_id] = guide.path
            item=tournaments.get(guide.source_id)
            path=local_path(resolve_tournament_storefront_href(item)) if item else stem
            path=path.rsplit('/',1)[-1]
        elif guide.kind=='clubs':
            path=local_path(resolve_team_storefront_href(team_id=guide.source_id,team_name=guide.name,performers=performers)).rsplit('/',1)[-1]
        elif guide.kind=='artists':
            item=performers.get(guide.source_id)
            custom=local_path(item.storefront_href) if item else ''
            path='concert/'+(custom.rsplit('/',1)[-1] if custom else storefront_slugify(guide.name)+'-tickets')
        elif guide.kind=='cities': path='city/'+stem.removesuffix('-events').removesuffix('-event-tickets')+'-event-tickets'
        elif guide.kind=='venues': path='stadiums/'+stem.removesuffix('-stadium')
        else:
            item=categories.get(int(guide.source_id)) if guide.source_id.isdigit() else None
            path=item.slug if item and item.slug else stem
        if guide.kind in ('competitions','clubs','sports') and not path.endswith('-tickets'):path+='-tickets'
        verified = REFERENCE_ROUTES.get(guide.name.casefold())
        if verified and ((guide.kind=='venues' and verified.startswith('stadiums/')) or (guide.kind=='cities' and verified.startswith('city/')) or (guide.kind in ('competitions','clubs','sports') and '/' not in verified) or (guide.kind=='artists' and verified.startswith('concert/'))):
            path=verified
        if guide.kind == 'artists':
            path = path.removeprefix('concert/').removesuffix('-tickets') + '-tickets'
        if path in rows and rows[path]['target']!=guide.path:path=guide.kind+'/'+path
        add(path,guide.path,'guide',path);add(guide.path,guide.path,'guide',path)
        if guide.kind == 'artists':
            if guide.source_id in comedians:
                add('comedy/' + path, guide.path, 'guide', path)
            artist_paths[guide.source_id] = re.sub(r'-(?:19|20)\d{2}(?=-tickets$)', '', path.rsplit('/', 1)[-1])
        if guide.kind=='venues':add(path+'-tickets',guide.path,'guide',path)
    # Fetch routing fields once. Keep upcoming fixtures first for slug collisions.
    upcoming_ids = set(upcoming_events().order_by().values_list('pk', flat=True))
    events = list(Event.objects.select_related('performer_a').only(
        'event_id', 'external_numeric_id', 'match_date', 'match_name', 'tournament_name',
        'tournament_id', 'performer_a__name', 'performer_b_id', 'team_id_a', 'team_id_b',
        'category_id', 'category_name', 'parent_category_name', 'subcategory_name',
        'timezone', 'timezone_name', 'stadium_name',
    ).order_by('match_date', 'event_id'))
    events.sort(key=lambda event: event.pk not in upcoming_ids)
    bases={event.pk:event_storefront_slug(event) for event in events}
    from .taxonomy import music_events_q
    music_ids = set(Event.objects.filter(music_events_q()).values_list('pk', flat=True))
    counts=Counter(bases.values())
    public_ids = dict(EventPublicId.objects.values_list('event_id', 'pk'))
    for event in events:
        base=bases[event.pk]
        suffix='/event/'+str(event.external_numeric_id or event.pk)
        public_id = public_ids.get(str(event.pk))
        path = base + '-' + str(public_id or event.pk) if base in rows else base
        if event.pk in music_ids:
            artist_path = next((artist_paths[key] for key in (
                event.performer_a_id, event.team_id_a, event.performer_b_id, event.team_id_b
            ) if key in artist_paths), None)
            # A fresh sync may have performers before the guide index is published.
            performer = performers.get(event.performer_a_id) or performers.get(event.team_id_a)
            name = getattr(performer, 'name', '') or getattr(event, 'team_name_a', '')
            title = storefront_slugify(name or event.match_name or '') or str(event.pk)
            concert_base = 'concert/' + (artist_path or title.removesuffix('-tickets') + '-tickets')
            # Upcoming shows are processed first. Keep each additional show addressable.
            path = concert_base
            if path in rows:
                day = event.match_date.date().isoformat() if event.match_date else 'undated'
                stem = concert_base.removesuffix('-tickets') + '-' + day
                path = stem + '-tickets'
                number = 2
                while path in rows:
                    path = f'{stem}-{number}-tickets'
                    number += 1
            add(concert_base + '/event/' + str(event.pk), str(event.pk), 'event', path)
            add(concert_base + suffix, str(event.pk), 'event', path)
        add(path,str(event.pk),'event',path)
        add('events/'+str(event.pk),str(event.pk),'event',path)
        public_id = public_ids.get(str(event.pk))
        if public_id:
            ticket_path = base + '-' + str(public_id)
            add(ticket_path,str(event.pk),'event',path)
            add('event-public/'+str(public_id),str(event.pk),'event',path)
            for alias in (path, 'events/'+str(event.pk), ticket_path, 'event-public/'+str(public_id)):
                if rows[alias]['target'] == str(event.pk):
                    rows[alias]['ticket_slug'] = path
        add(base+suffix,str(event.pk),'event',path)
        add(base,str(event.pk),'event',path)
    from cms.models import SitePage
    pages = SitePage.objects.filter(slug__startswith='epl-company-', page_type=SitePage.TYPE_CONTENT,
                                    is_published=True).order_by('pk').values_list('slug', flat=True)
    for slug in pages:
        add(slug.removeprefix('epl-company-'), slug.removeprefix('epl-company-'), 'company', slug.removeprefix('epl-company-'))
    # Build the previous flat index first so every historical URL, including
    # year-free and numbered aliases, still resolves to the same event.
    canonicalize(rows)
    tournament_paths = {
        key: rows[target]['canonical'].rsplit('/', 1)[-1].removesuffix('-tickets')
        for key, target in competition_guides.items()
    }
    from .search_routes import publish
    nest_tournament_events(rows, events, tournaments, tournament_paths, music_ids)
    publish(rows, events, music_ids, upcoming_ids, categories, artist_paths)
    for event in events:
        if event.pk in music_ids:
            continue
        flat = bases[event.pk]
        target = str(event.pk)
        if rows.get(flat, {}).get('target') != target:
            suffix = public_ids.get(target) or target
            flat = f"{flat.removesuffix('-tickets')}-{suffix}-tickets"
            add(flat, target, 'event', flat)
        alias = rows.get('events/' + target)
        if alias and alias.get('target') == target:
            alias['flat_slug'] = flat
    return rows


def nest_tournament_events(rows, events, tournaments, tournament_paths, music_ids):
    from cms.slugs import storefront_slugify

    destinations = {}
    for event in events:
        if event.pk in music_ids:
            continue
        tournament = tournaments.get(event.tournament_id)
        name = (tournament.tournament_name if tournament else '') or event.tournament_name
        parent = tournament_paths.get(event.tournament_id) or without_years(
            storefront_slugify(name or '').removesuffix('-tickets'))
        if not parent:
            continue
        match = without_years(storefront_slugify(event.match_name or '').removesuffix('-tickets'))
        if not match:
            match = 'event'
        stem = f'{parent}/{match}'
        path = stem + '-tickets'
        if path in rows:
            # Keep repeated fixtures separately bookable, including same-day games.
            token = hashlib.sha256(str(event.pk).encode()).hexdigest()
            path = f'{stem}-e{token[:10]}-tickets'
            if path in rows:
                path = f'{stem}-e{token}-tickets'
        target = str(event.pk)
        destinations[target] = path
        rows[path] = {'kind': 'event', 'target': target}

    for row in rows.values():
        if row['kind'] == 'event' and row['target'] in destinations:
            path = destinations[row['target']]
            row.update(canonical='/en/' + path, ticket_slug=path)
    return rows

SECTION_TARGETS = {
    'competitions': 'competitions', 'clubs': 'clubs', 'artists': 'artists',
    'cities': 'cities', 'venues': 'venues', 'football': 'sports/football',
    'concerts': 'events', 'sports': 'events', 'trending': 'events',
    'picks': 'events', 'why': 'events',
}


def homepage_aliases(sections, routes, *, validate=False):
    """Map new storefront paths to the original identity, never to another alias."""
    from cms.models import SitePage
    from cms.seo_routes import is_private_path

    aliases = {}
    if not any(s.get('url_slug') or s.get('cta_href') or any(c.get('href_override') for c in s.get('items', []))
               for s in sections.values() if s.get('kind') != 'links'):
        return aliases
    company = {'about-us', 'faq', 'contact-us', 'terms-and-conditions', 'legal-privacy-policy',
               'sell-your-tickets', 'track-order'}
    company.update(slug.removeprefix('epl-company-') for slug in SitePage.objects.filter(
        slug__startswith='epl-company-', page_type=SitePage.TYPE_CONTENT
    ).values_list('slug', flat=True))

    def original(path):
        row = routes.get(path)
        return row if row and not row.get('alias') else None

    def path_of(href):
        if not href:
            return ''
        parts = urlsplit(href)
        if parts.netloc and parts.hostname not in ('eplworld.com', 'tickets.eplworld.com'):
            return ''
        return re.sub(r'^(?:en|ar)(?:/|$)', '', unquote(parts.path).strip('/'))

    def register(path, target, *, section_slug=False):
        if not path or not target:
            return
        # Existing destinations remain links. A section slug, however, must
        # never claim another page or a framework-owned URL.
        existing = original(path)
        if (existing or path in company or is_private_path('/' + path)
                or path.split('/')[0] in ('blog', 'image-credits', 'en', 'ar', 'events', 'event-public', '_next')):
            if validate and section_slug and existing != target:
                raise ValueError('This section slug belongs to an existing page. Choose another slug.')
            return
        nested = re.fullmatch(r'(?:concert/)?[^/]+/event/([^/]+)', path)
        if nested and (target.get('kind') != 'event' or nested[1] != target['target']):
            if validate:
                raise ValueError('Keep the original event ID or enter only the new slug.')
            return
        if path in aliases and aliases[path] != target:
            if validate:
                raise ValueError(f'/{path} is already assigned to a different homepage destination.')
            return
        aliases[path] = target

    for key, section in sections.items():
        if not section.get('visible') or section['kind'] == 'links':
            continue
        focus = {'kind': 'home', 'target': key, 'canonical': '/en'}
        destination = path_of(section.get('cta_href'))
        target = original(destination) or original(SECTION_TARGETS.get(key))
        if not target and key == 'football':
            target = original('football-tickets') or original('events')
        if target and target.get('kind') == 'directory' and target['target'] == 'events' and key in ('concerts', 'sports'):
            target = {**target, 'category': key}
        register(section.get('url_slug'), target or focus, section_slug=True)
        register(destination, target or focus)
        for card in section.get('items', []):
            if not card.get('href_override'):
                continue
            ref = card['ref']
            if section['kind'] == 'events':
                source = original('events/' + ref)
            elif section['kind'] == 'guides':
                source = original(card.get('path') or ref)
            else:
                source = original(path_of(card['body'])) if card.get('body', '').startswith('/en/') else None
                source = source or focus
            register(path_of(card.get('href')), source)
    return {path: {**row, 'alias': True} for path, row in aliases.items()}


def decorate(data=None, entries=None, *, cached_routes_only=False):
    index=route_index(cached_only=True) if cached_routes_only else route_index()
    def link(href):
        if not isinstance(href,str) or not href.startswith('/en/'):return href
        path,mark,query=href[4:].partition('?')
        route=index.get(path)
        return route['canonical']+(mark+query if mark else '') if route and not route.get('alias') else href
    def guide(card):
        route=index.get(card.get('path',''))
        if route:card['href']=route['canonical']
    if entries is not None:
        for card in entries:
            guide(card)
            for venue in (card.get('cityGuide') or {}).get('venues', []):
                guide(venue)
    if data is not None:
        data_events = data.get('events', [])
        if index and data_events:
            data_events[:] = [e for e in data_events if 'events/'+str(e['event_id']) in index]
        for event in data_events:
            if event.get('schema_venue'):
                # Translated card labels do not identify a venue in the route index.
                venue = None
                for name in (event['schema_venue'].get('name'), event.get('stadium_name')):
                    if name:
                        venue = index.get('venues/' + route_slug(name))
                        if venue:
                            break
                venue_url = venue['canonical'] if venue and venue['kind'] == 'guide' else None
                # A CMS venue-guide slug need not have a published storefront page.
                location = dict(event['schema_venue'])
                location.pop('url', None)
                location.pop('@id', None)
                if venue_url and venue_url.startswith('/en/stadiums/'):
                    location['url'] = venue_url
                event['schema_venue'] = location
            route=index.get('events/'+str(event['event_id']))
            if route:event['slug']=route.get('ticket_slug') or route['canonical'].removeprefix('/en/')
            if event.get('bg_image')==event.get('team_image_a'):event.pop('team_image_a',None)
            for key in list(event):
                if event[key] in ('',None):event.pop(key)
        for cards in data.get('navigation_groups',{}).values():
            for card in cards:guide(card)
        for section in data.get('sections',{}).values():
            if section.get('cta_href'):section['cta_href']=link(section['cta_href'])
            for card in section.get('items',[]):
                if not card.get('href_override'):
                    guide(card)
                    if card.get('href'):card['href']=link(card['href'])
                if card.get('body','').startswith('/en/'):card['body']=link(card['body'])
        for card in data.get('city_entries',[]):guide(card)
        for key in ('cta_url','help_url'):
            if key in data.get('site',{}):data['site'][key]=link(data['site'][key])
        for menu in data.get('site',{}).get('menus',{}).values():
            for item in menu.get('items',[]):
                href=item.get('href','')
                item['href']=link(href)
    return data

@api_view(['GET'])
@permission_classes([AllowAny])
def resolve_public_route(request):
    path=unquote(request.query_params.get('path','')).strip('/')
    if len(path)>512:return Response({'error':'Invalid path'},status=400)
    row=route_index().get(path)
    if not row and '/' not in path:
        from cms.models import SitePage
        if SitePage.objects.filter(slug='epl-company-' + path, page_type=SitePage.TYPE_CONTENT, is_published=True).exists():
            row = {'target': path, 'kind': 'company', 'canonical': '/en/' + path}
    return Response(row or {'error':'Not found'},status=200 if row else 404)
