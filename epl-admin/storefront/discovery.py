"""Bounded dynamic discovery reads, separate from prebuilt public page endpoints."""
import hashlib
import json
from datetime import timedelta
from decimal import Decimal
from django.core.cache import caches
from django.core.serializers.json import DjangoJSONEncoder
from django.http import HttpResponse
from redis.exceptions import RedisError
from django.db.models import F, OuterRef, Q, Subquery
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.exceptions import NotFound, ValidationError, APIException
from rest_framework.response import Response
from api.filters.events import CmsEventFilterSet
from api.serializers import EventListSerializer
from api.views.events import EventViewSet
from cms.event_lifecycle import upcoming_events
from .builders import project
from .guides import entry
from .models import GuideEntry, PageSnapshot

KINDS = {'competitions', 'clubs', 'artists', 'sports', 'cities', 'venues'}
EVENT_FIELDS = {'event_id', 'match_name', 'slug', 'tournament_id', 'tournament_name',
    'team_id_a', 'team_id_b', 'team_name_a', 'team_name_b', 'match_date', 'match_time',
    'stadium_name', 'city_name', 'bg_image', 'team_image_a', 'team_image_b', 'stadium_image', 'category_name', 'parent_category_name', 'currency'}


class IndexUnavailable(APIException):
    status_code = 503
    default_detail = 'Catalog is being prepared. Please try again shortly.'


def listing_overview(events, guide):
    from cms.models import InventorySnapshot
    from cms.pages.event_serialize import football_season
    from .ticket_totals import refresh_quantities
    now = timezone.now()
    fresh_since = now - timedelta(minutes=15)
    latest = InventorySnapshot.objects.filter(event_id=OuterRef('pk'), captured_at__lte=now).order_by('-captured_at', '-pk')
    rows = list(events.order_by().annotate(snapshot_pk=Subquery(latest.values('pk')[:1]))
                .values_list('pk', 'lifecycle_start', 'supplier_total_tickets', 'synced_at', 'snapshot_pk'))
    # Each event references exactly one complete supplier check, even across pagination.
    snapshots = InventorySnapshot.objects.in_bulk([pk for _, _, _, _, pk in rows if pk])
    quantities, missing, stale, starts = {}, [], [], []
    oldest = now
    for event_id, start, catalog_quantity, synced_at, pk in rows:
        if start:
            starts.append(start)
        snapshot = snapshots.get(pk)
        if snapshot and (catalog_quantity is None or snapshot.captured_at >= synced_at):
            quantities[event_id] = snapshot.ticket_count
            checked = snapshot.captured_at
        elif catalog_quantity is not None:
            quantities[event_id] = catalog_quantity
            checked = synced_at
        else:
            missing.append(event_id)
            continue
        oldest = min(oldest, checked)
        if checked < fresh_since:
            stale.append(event_id)
    refreshed = refresh_quantities(missing, stale)
    quantities.update((key, count) for key, count in refreshed.items() if count is not None)
    season = None
    if guide and guide.kind in ('clubs', 'competitions') and starts:
        first, last = (football_season(start.date()) for start in (min(starts), max(starts)))
        if first == last:
            season = first
    prices = {}
    for snapshot in snapshots.values():
        if snapshot.captured_at < now - timedelta(minutes=30):
            continue
        for currency, data in snapshot.currencies.items():
            count = data.get('ticket_count', 0)
            if not count or not data.get('fees_included') or not data.get('minimum_price') or not data.get('average_price'):
                continue
            minimum = Decimal(data['minimum_price'])
            group = prices.setdefault(currency, {'min': minimum, 'total': 0, 'count': 0})
            group['min'] = min(group['min'], minimum)
            group['total'] += Decimal(data['average_price']) * count
            group['count'] += count
    return {'events': len(rows), 'season': season,
            'tickets': sum(quantities.values()) if len(quantities) == len(rows) else None,
            'tickets_as_of': oldest.isoformat() if len(quantities) == len(rows) else None,
            'tickets_stale': bool(stale),
            'prices': [{'currency': code, 'minimum': group['min'],
                        'average': (group['total'] / group['count']).quantize(Decimal('0.01'))}
                       for code, group in sorted(prices.items())]}


def cached_listing_overview(events, guide, path, filters=()):
    # Inventory covers the whole schedule, independent of locale and pagination.
    scope = json.dumps([path, filters], ensure_ascii=True)
    key = 'listing-overview:v3:' + hashlib.sha256(scope.encode()).hexdigest()
    cache = caches['storefront']
    try:
        cached = cache.get(key)
        if cached is not None:
            return cached
    except (RedisError, OSError):
        pass
    overview = listing_overview(events, guide)
    try:
        cache.set(key, overview, timeout=30 if overview['tickets'] is not None else 2)
    except (RedisError, OSError):
        pass
    return overview


def listing_artwork(ids):
    """Batch the ticket header's artwork overrides for the current result page."""
    from cms.models import SitePage, PageSection, SectionItem
    from .homepage import PAGE_SLUG, SECTIONS
    pages = SitePage.objects.filter(
        Q(extra__catalog_id__in=ids) | Q(extra__entity_id__in=ids),
        extra__entity_kind='event', is_published=True)
    artwork = {}
    cards = SectionItem.objects.filter(
        section__page__slug=PAGE_SLUG, section__page__is_published=True,
        section__key__in=['epl-' + key for key, spec in SECTIONS.items() if spec[1] == 'events'],
        section__is_visible=True, section__extra__mode='manual', is_visible=True,
        extra__ref__in=ids, extra__image_override=True,
    ).exclude(image_url='').order_by('section__sort_order', 'sort_order', 'pk')
    for key, url in cards.values_list('extra__ref', 'image_url'):
        artwork.setdefault(str(key), url)
    heroes = PageSection.objects.filter(page__in=pages, key='hero', is_visible=True)
    for extra, url in heroes.exclude(background_image_url='').order_by('-pk').values_list('page__extra', 'background_image_url'):
        artwork[str(extra.get('catalog_id') or extra.get('entity_id'))] = url
    for extra, url in pages.exclude(seo_image_url='').order_by('updated_at', '-pk').values_list('extra', 'seo_image_url'):
        artwork[str(extra.get('catalog_id') or extra.get('entity_id'))] = url
    return artwork


def listing_facts(event, kind, artwork):
    from cms.event_seo import stage_performers, schema_start, venue_schema_type
    from cms.event_lifecycle import effective_start, public_state
    from cms.module_copy import event_timezone
    venue = event.venue
    name = (venue.name if venue else '') or event.stadium_name
    country = (venue.country_code if venue else '') or event.country_name or (venue.country_name if venue else '') or ''
    address = {'@type': 'PostalAddress', 'addressLocality': event.city_name or (venue.city_name if venue else ''),
               'addressCountry': 'AE' if country.lower() in ('united arab emirates', 'uae') else country}
    if venue:
        address.update(streetAddress=venue.address, postalCode=venue.postal_code, addressRegion=venue.address_region)
    start = schema_start(event, effective_start(event), event_timezone(event))
    state = public_state(event)
    result = dict(schema_start=start.isoformat() if start else None, lifecycle=state,
                  event_status=state['status'], schema_image=artwork.get(str(event.pk)))
    if name and name.strip().casefold() not in ('tba', 'tbc'):
        result['schema_venue'] = {'@type': venue_schema_type(name, kind), 'name': name,
                                  'address': {k: v for k, v in address.items() if v}}
    if kind in ('MusicEvent', 'ComedyEvent'):
        result['schema_performers'] = stage_performers(event)
    elif kind == 'SportsEvent':
        result['schema_performers'] = [{'@type': 'SportsTeam', 'name': team}
                                       for team in (event.team_name_a, event.team_name_b) if team]
    return result


def filtered_events(guide):
    qs = upcoming_events(EventViewSet.queryset.all())
    if guide is None:
        return qs
    identity = guide.source_id
    if guide.kind == 'competitions':
        return qs.filter(Q(tournament_id=identity) | Q(tournament_id_external=identity))
    if guide.kind in ('clubs', 'artists'):
        return qs.filter(Q(performer_a_id=identity) | Q(performer_b_id=identity) | Q(team_id_a=identity) | Q(team_id_b=identity))
    if guide.kind == 'venues':
        return qs.filter(Q(venue_id=identity) | Q(stadium_id=identity) | Q(stadium_name=guide.name))
    if guide.kind == 'cities':
        return qs.filter(city_name=guide.name)
    return qs.filter(Q(category_id=identity) | Q(category__parent_id=identity) | Q(category_name=guide.name))


def directory_events(directory, kind):
    fields = {
        'competitions': ('tournament_id', 'tournament_id_external'),
        'clubs': ('performer_a_id', 'performer_b_id', 'team_id_a', 'team_id_b'),
        'artists': ('performer_a_id', 'performer_b_id', 'team_id_a', 'team_id_b'),
        'venues': ('venue_id', 'stadium_id'), 'cities': (), 'sports': ('category_id', 'category__parent_id'),
    }
    # Bound values use the event column's collation on older catalog databases.
    members = list(directory.order_by().values_list('source_id', 'name'))
    identities = [identity for identity, _ in members if identity]
    match = Q()
    for field in fields[kind]:
        match |= Q(**{field + '__in': identities})
    name_field = {'venues': 'stadium_name', 'cities': 'city_name', 'sports': 'category_name'}.get(kind)
    if name_field:
        match |= Q(**{name_field + '__in': [name for _, name in members if name]})
    return filtered_events(None).filter(match)


@api_view(['GET'])
@permission_classes([AllowAny])
def discovery(request):
    if len(request.META.get('QUERY_STRING', '')) > 2400:
        raise ValidationError('Discovery request is too long.')
    revisions = list(PageSnapshot.objects.order_by('key').values_list('key', 'requested_revision', 'built_revision'))
    # Expire cached listings together when the shared offer revision rotates.
    # Card-only and navigation traffic should not invalidate the whole catalogue.
    inventory_revision = 0
    if not request.query_params.get('mode'):
        from cms.public_cache import INVENTORY_WIRE_KEY
        try:
            inventory_revision = caches['default'].get(INVENTORY_WIRE_KEY, 0)
        except (RedisError, OSError):
            pass
    identity = json.dumps([revisions, inventory_revision, sorted(request.query_params.lists())], sort_keys=True)
    key = 'discovery:v18:' + hashlib.sha256(identity.encode()).hexdigest()
    shared = caches['storefront']
    try:
        body = shared.get(key)
    except (RedisError, OSError):
        body = None
    if body is None:
        from api.services.public_event_fields import hydrate_response
        result = hydrate_response(read_discovery(request), request.query_params.get('locale', 'en'))
        from .routing import decorate
        decorate(result.data.get("data"), result.data.get("entries"))
        body = json.dumps(result.data, cls=DjangoJSONEncoder, separators=(',', ':')).encode()
        try:
            data = result.data.get('data', {})
            if 'total_tickets' not in data or data['total_tickets'] is not None:
                shared.set(key, body, timeout=30)
        except (RedisError, OSError):
            pass
    response = HttpResponse(body, content_type='application/json')
    response['Cache-Control'] = 'no-store'
    return response


def read_discovery(request):
    """Return a window of fixtures and totals for the full matching schedule."""
    path = request.query_params.get('path', 'events').strip('/')
    locale = request.query_params.get('locale', 'en')
    if locale not in ('en', 'ar'):
        raise ValidationError('Unsupported locale.')
    parts = path.split('/')
    if len(path) > 300 or len(parts) > 2 or parts[0] not in KINDS | {'events'}:
        raise NotFound()
    if parts[0] == 'events' and len(parts) != 1:
        raise NotFound()
    query = request.query_params.get('q', '').strip()
    city = request.query_params.get('city', '')
    if len(query) > 120 or len(city) > 255:
        raise ValidationError('Search value is too long.')
    try:
        offset = int(request.query_params.get('offset', '0'))
        if offset < 0 or offset > 100000:
            raise ValueError()
    except ValueError:
        raise ValidationError('Invalid catalog offset.')
    if not PageSnapshot.objects.filter(key='en/layout', built_revision__gt=0).exists():
        raise IndexUnavailable()
    mode = request.query_params.get('mode', '')
    if mode == 'suggest' and query:
        guides = GuideEntry.objects.filter(Q(name__icontains=query) | Q(detail__icontains=query))
        clubs = list(guides.filter(kind='clubs').order_by('name', 'pk')[:3])
        club_ids = [club.source_id for club in clubs]
        qs = filtered_events(None)
        filters = CmsEventFilterSet({'search': query}, queryset=qs)
        if not filters.is_valid():
            raise ValidationError(filters.errors)
        matches = filters.qs.order_by('lifecycle_start', 'pk')[:4]
        # Home fixtures relate a club to its stadium, rather than its opponents' venues.
        home_venues = list(qs.filter(Q(performer_a_id__in=club_ids) | Q(team_id_a__in=club_ids))
            .order_by().values_list('venue_id', 'stadium_id', 'stadium_name').distinct()[:20])
        venue_ids = {str(value) for row in home_venues for value in row[:2] if value}
        venue_names = {row[2] for row in home_venues if row[2]}
        venues = list(GuideEntry.objects.filter(kind='venues').filter(
            Q(source_id__in=venue_ids) | Q(name__in=venue_names) | Q(name__icontains=query))
            .order_by('name', 'pk')[:3])
        others = list(guides.exclude(kind__in=('clubs', 'venues')).order_by('name', 'pk')[:3])
        entries = [entry(row) for row in clubs + venues + others]
        if locale == 'ar':
            from .menu_layout import translator
            translate = translator()
            for card in entries:
                card['name'] = translate(card['name'])
                card['detail'] = translate(card['detail'])
        return Response({'data': {'events': project(EventListSerializer, matches, EVENT_FIELDS, locale=locale),
            'tournaments': [], 'performers': [], 'venues': [], 'categories': []},
            'entries': entries, 'meta': {'next_offset': None, 'limit': 13, 'cities': [], 'path': path}})
    if mode in ('suggest', 'recent'):
        rows = GuideEntry.objects.all()
        if mode == 'recent':
            paths = request.query_params.get('paths', '').split(',')
            if len(paths) > 6 or any(len(value) > 300 for value in paths):
                raise ValidationError('Invalid recently viewed guides.')
            rows = rows.filter(pk__in=paths)
        elif query:
            rows = rows.filter(Q(name__icontains=query) | Q(detail__icontains=query))
        else:
            rows = rows.none()
        response = Response({'data': {'events': [], 'tournaments': [], 'performers': [], 'venues': [], 'categories': []},
            'entries': [entry(row) for row in rows.order_by('name', 'pk')[:6]],
            'meta': {'next_offset': None, 'limit': 6, 'cities': [], 'path': path}})
        response['Cache-Control'] = 'no-store'
        return response
    if mode == 'navigation':
        guide = GuideEntry.objects.filter(pk=path, kind__in=('competitions', 'clubs')).first()
        if guide is None:
            raise NotFound()
        qs = filtered_events(guide)
        data = {'events': [], 'tournaments': [], 'performers': [], 'venues': [], 'categories': []}
        entries = []
        if guide.kind == 'competitions':
            ids = set()
            for values in qs.values_list('performer_a_id', 'performer_b_id', 'team_id_a', 'team_id_b').distinct():
                ids.update(str(value) for value in values if value)
            entries = [entry(row) for row in GuideEntry.objects.filter(kind='clubs', source_id__in=ids).order_by('name', 'pk')]
            if locale == 'ar':
                from cms.i18n import fetch_catalog_name_map, localize_display_label
                names = fetch_catalog_name_map(locale)
                for card in entries:
                    card['name'] = localize_display_label(card['name'], locale, names)
        else:
            data['events'] = project(EventListSerializer, qs.order_by('lifecycle_start', 'pk')[:12], EVENT_FIELDS)
        return Response({'data': data, 'entries': entries, 'meta': {
            'next_offset': None, 'limit': 100 if guide.kind == 'competitions' else 12, 'cities': [], 'path': path}})
    if mode not in ('', 'cards'):
        raise ValidationError('Invalid discovery mode.')
    if mode == 'cards' and (len(parts) != 2 or parts[0] != 'competitions'):
        raise ValidationError('Card mode requires a competition.')
    guide = GuideEntry.objects.filter(pk=path).first() if len(parts) == 2 else None
    if len(parts) == 2 and guide is None:
        raise NotFound()
    limit = 20
    result = {'events': [], 'tournaments': [], 'performers': [], 'venues': [], 'categories': []}
    guide_rows = GuideEntry.objects.all()
    if query:
        guide_rows = guide_rows.filter(Q(name__icontains=query) | Q(detail__icontains=query))
    next_offset = None
    cities = []
    teams = []
    venues = []
    stats = {}
    overview = None
    if len(parts) == 1 and parts[0] in KINDS:
        directory = guide_rows.filter(kind=parts[0])
        overview = cached_listing_overview(directory_events(directory, parts[0]), None, path,
                                           [('q', query)] if query else ())
        stats = {'guides': directory.count()}
        rows = list(directory.order_by('name', 'pk')[offset:offset + limit + 1])
        next_offset = offset + limit if len(rows) > limit else None
        entries = [entry(row) for row in rows[:limit]]
    else:
        qs = filtered_events(guide)
        category = request.query_params.get('category', '')
        from .taxonomy import music_events_q, other_sports_q
        music = music_events_q()
        if category == 'concerts':
            qs = qs.filter(music)
        elif category == 'sports':
            qs = qs.filter(other_sports_q())
        elif category:
            raise ValidationError('Invalid event category.')
        # Facets are scoped to this guide/category, not to just the loaded result page.
        def distinct_names(field):
            return list(qs.exclude(**{field: ''}).filter(**{field + '__isnull': False})
                        .order_by(field).values_list(field, flat=True).distinct())
        if mode != 'cards':
            cities = distinct_names('city_name')
            venues = distinct_names('stadium_name')
            teams = sorted(set(distinct_names('team_name_a')) | set(distinct_names('team_name_b')))
            stats = {'events': qs.count(), 'cities': len(cities), 'venues': len(venues)}
        side = request.query_params.get('side')
        if side:
            if not guide or guide.kind != 'clubs' or side not in ('home', 'away'):
                raise ValidationError('Invalid home or away filter.')
            identity = guide.source_id
            qs = qs.filter(Q(performer_a_id=identity) | Q(team_id_a=identity)) if side == 'home' else qs.filter(Q(performer_b_id=identity) | Q(team_id_b=identity))
        team = request.query_params.get('team')
        if team:
            qs = qs.filter(Q(team_name_a=team) | Q(team_name_b=team))
        venue = request.query_params.get('venue')
        if venue:
            qs = qs.filter(stadium_name=venue)
        filters = CmsEventFilterSet({'search': query, 'city': city,
            'date_from': request.query_params.get('from', '')}, queryset=qs)
        if not filters.is_valid():
            raise ValidationError(filters.errors)
        scope = [(key, request.query_params[key]) for key in ('category', 'city', 'from', 'q', 'side', 'team', 'venue')
                 if request.query_params.get(key)]
        if mode != 'cards' and request.query_params.get('include_overview') != '0':
            overview = cached_listing_overview(filters.qs, guide, path, scope)
        rows = list(filters.qs.order_by(F('lifecycle_start').asc(nulls_last=True), 'pk')[offset:offset + limit + 1])
        next_offset = offset + limit if len(rows) > limit else None
        result['events'] = project(EventListSerializer, rows[:limit], EVENT_FIELDS, locale=locale)
        from cms.event_seo import event_schema_type, public_offer, schema_organizer
        from cms.inventory_snapshots import summaries
        snapshots = summaries([event.pk for event in rows[:limit]]) if rows else {}
        include_schema = mode != 'cards' and bool(rows)
        artwork = listing_artwork([str(row.pk) for row in rows[:limit]]) if include_schema else {}
        for card, event in zip(result['events'], rows):
            card['schema_type'] = event_schema_type(event)
            if include_schema:
                card.update(listing_facts(event, card['schema_type'], artwork))
            card['organizer'] = schema_organizer(event)
            card['seo_offer'] = public_offer(event, snapshots.get(str(event.pk), {}))
        entries = ([entry(guide)] + [entry(row) for row in GuideEntry.objects.filter(kind=guide.kind).exclude(pk=guide.pk).order_by('name', 'pk')[:4]]) if guide else [entry(row) for row in guide_rows.order_by('name', 'pk')[:20]] if query else []
    if guide and guide.path == 'sports/sightseeing' and locale == 'en' and offset == 0 and mode != 'cards':
        from cms.models import PageSection
        from cms.rich_text import sanitize_blog_html
        body = PageSection.objects.filter(
            page__slug='sightseeing-tickets', page__is_published=True,
            key='guide-en', is_visible=True,
        ).values_list('body', flat=True).first()
        if body:
            entries[0]['guideHtml'] = sanitize_blog_html(body).replace(
                'href="/en/london-new-years-eve-fireworks-tickets"',
                'href="/en/sightseeing/london-new-years-eve-fireworks-tickets"',
            )
    if guide and guide.kind == 'cities' and offset == 0 and mode != 'cards':
        from .city_guides import build_city_guide
        entries[0]['cityGuide'] = build_city_guide(guide, locale)
    if guide and guide.kind == 'venues':
        from api.models import Venue
        from cms.event_seo import venue_schema_facts
        venue = Venue.objects.get(pk=guide.source_id)
        entries[0]['banner_image'] = venue.banner_image
        entries[0]['bg_image'] = venue.bg_image
        entries[0]['venueFacts'] = venue_schema_facts(venue)
        if offset == 0 and mode != 'cards':
            from .venue_guides import build_venue_guide
            entries[0]['venueGuide'] = {**build_venue_guide(venue, locale), 'slug': guide.path.split('/')[-1]}
    if locale == 'ar' and offset == 0 and mode != 'cards' and path in ('sports/tennis', 'sports/cricket'):
        from cms.arabic_competition_guides import arabic_competition_guides

        result['arabic_guide'] = arabic_competition_guides().get(path.split('/')[1] + '-tickets', '')
    if overview is not None:
        result['total_tickets'] = overview['tickets']
        result['total_tickets_as_of'] = overview['tickets_as_of']
    response = Response({'data': result, 'entries': entries, 'meta': {
        'next_offset': next_offset, 'limit': limit, 'stats': stats, 'overview': overview, 'teams': teams, 'venues': venues, 'cities': cities, 'path': path}})
    response['Cache-Control'] = 'no-store'
    return response
