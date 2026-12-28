"""Cached navigation, with a bounded response for the Other tickets menu."""
import hashlib
from collections import defaultdict
from django.core.cache import caches
from django.http import JsonResponse
from django.views.decorators.http import require_safe
from redis.exceptions import RedisError
from django.db.models import Min, Q
from api.models import Performer, Tournament
from cms.event_lifecycle import apply_public_state
from cms.public_cache import with_cms_request_memo
from cms.supplier_media import hosted_supplier_image
from .discovery import filtered_events
from .guides import entry
from .models import GuideEntry, PageSnapshot
from .routing import decorate
from .taxonomy import football_events_q, music_events_q
from .venue_guides import venue_menu_backgrounds


LOCATION_LIMIT = 8
OTHER_EVENT_LIMIT = 3


def _other_ids(upcoming, mapped):
    """Prioritise dates outside the sport menus, then fill gaps with other sports."""
    eligible = upcoming.exclude(music_events_q() | football_events_q())
    outside = eligible.exclude(Q(tournament_id__in=mapped) | Q(tournament_id_external__in=mapped))
    picks = list(outside.values_list('pk', 'lifecycle_start')[:OTHER_EVENT_LIMIT])
    ids = [pk for pk, _ in picks]
    if len(ids) < OTHER_EVENT_LIMIT:
        # Promote different kick-off times, even if the supplier lists several versions.
        extra = (eligible.exclude(pk__in=ids).exclude(lifecycle_start__in=[start for _, start in picks if start])
                 .values('lifecycle_start').annotate(first_id=Min('pk')).order_by('lifecycle_start'))
        ids.extend(extra.values_list('first_id', flat=True)[:OTHER_EVENT_LIMIT - len(ids)])
    return ids


@require_safe
@with_cms_request_memo
def navigation(request):
    other_only = request.GET.get('menu') == 'other'
    locale = 'ar' if request.GET.get('locale') == 'ar' else 'en'
    response = JsonResponse({'data': navigation_data(other_only, locale)})
    response['Cache-Control'] = 'no-store'
    return response


def navigation_data(other_only=False, locale='en'):
    revisions = list(PageSnapshot.objects.order_by('key').values_list('key', 'requested_revision', 'built_revision'))
    key = f'navigation:v12:{locale}:' + ('other:' if other_only else 'all:') + hashlib.sha256(repr(revisions).encode()).hexdigest()
    cache = caches['storefront']
    try:
        payload = cache.get(key)
    except (RedisError, OSError):
        payload = None
    if payload is None:
        ordered = GuideEntry.objects.order_by('name', 'pk')
        if other_only:
            # Only IDs are needed to identify which dates have their own sport menu.
            index = GuideEntry.objects.filter(kind__in=('competitions', 'sports')).only('kind', 'source_id')
            guides = []
        else:
            index = list(ordered.filter(kind__in=('clubs', 'artists', 'competitions', 'sports')))
            guides = list(index)
        for kind in ('cities', 'venues'):
            guides.extend(ordered.filter(kind=kind)[:LOCATION_LIMIT])
        clubs = {g.source_id: g for g in guides if g.kind == 'clubs'}
        members, fixtures = defaultdict(set), defaultdict(list)
        events, concerts = [], []
        competition_fixtures = defaultdict(list)
        sports = {g.source_id: g.path for g in index if g.kind == 'sports'}
        competition_guides = {g.source_id: g for g in index if g.kind == 'competitions'}
        sport_competitions = defaultdict(list)
        mapped = set()
        for tournament in Tournament.objects.filter(pk__in=competition_guides).only('pk', 'category_id'):
            guide = competition_guides.get(str(tournament.pk))
            sport = sports.get(str(tournament.category_id))
            if guide and sport:
                mapped.add(tournament.pk)
                sport_competitions[sport].append(guide.path)
        upcoming = filtered_events(None).select_related(None).order_by('lifecycle_start', 'pk')
        other = _other_ids(upcoming, mapped)
        if other_only:
            upcoming = upcoming.filter(pk__in=other)
        # Load just the fields needed by the menu and lifecycle rules. In particular, do
        # not read seating plans or run the inventory serializer for every upcoming event.
        events_query = (upcoming
                        .select_related('seo_lifecycle', 'venue')
                        .only('event_id', 'match_name', 'match_date', 'match_time', 'stadium_name',
                              'city_name', 'performer_a_id', 'performer_b_id', 'team_id_a', 'team_id_b',
                              'tournament_id', 'tournament_id_external', 'seo_lifecycle',
                              'timezone_name', 'timezone', 'venue__timezone')
                        .annotate(is_concert=music_events_q() | Q(subcategory_name__icontains='concert'))
                        .order_by('lifecycle_start', 'pk'))
        for event in events_query:
            event_id = str(event.pk)
            if event.is_concert:
                concerts.append(event_id)
            elif not other_only:
                ids = {str(value) for value in (event.performer_a_id, event.performer_b_id,
                                                event.team_id_a, event.team_id_b) if value} & clubs.keys()
                tournaments = {str(value) for value in (event.tournament_id, event.tournament_id_external)
                               if value} & competition_guides.keys()
                if not ids and not tournaments and event_id not in other:
                    continue
                for identity in ids:
                    fixtures[identity].append(event_id)
                for tournament_id in tournaments:
                    members[tournament_id].update(ids)
                    competition_fixtures[competition_guides[tournament_id].path].append(event_id)
            timing = apply_public_state(event, {'match_time': event.match_time})
            events.append({'event_id': event_id, 'match_name': event.match_name,
                           'match_date': timing['match_date'], 'match_time': timing['match_time'],
                           'stadium_name': event.stadium_name, 'city_name': event.city_name})

        cards = {kind: [] for kind in ('clubs', 'artists', 'competitions', 'sports', 'venues', 'cities')}
        artists = Performer.objects.filter(pk__in=[g.source_id for g in guides if g.kind == 'artists']).only(
            'pk', 'image', 'bg_image').in_bulk()
        venue_photos = venue_menu_backgrounds([g.source_id for g in guides if g.kind == 'venues'])
        for guide in guides:
            if guide.kind not in cards:
                continue
            card = entry(guide)
            if guide.kind == 'venues':
                card['bg_image'] = venue_photos.get(guide.source_id, '')
            if guide.kind == 'artists' and (artist := artists.get(guide.source_id)):
                images = (artist.bg_image, artist.image, guide.image)
                card['image'] = next((hosted_supplier_image(url) for url in images
                                      if url and not url.partition('?')[0].endswith('/')), '')
            cards[guide.kind].append(card)
        # A cold route index would read the entire catalog. The menu can use each
        # guide path and events/<id> alias until the regular page resolver warms it.
        decorate({'events': events}, [card for group in cards.values() for card in group],
                 cached_routes_only=other_only)
        payload = {
            'sports': cards['sports'], 'artists': cards['artists'],
            'cities': cards['cities'], 'venues': cards['venues'],
            'sport_competitions': {} if other_only else dict(sport_competitions),
            'competition_events': dict(competition_fixtures),
            'competition_cards': cards['competitions'],
            'clubs': cards['clubs'], 'events': events, 'concert_ids': concerts, 'other_ids': other,
            'competitions': {} if other_only else {g.path: [c.path for c in clubs.values() if c.source_id in members[g.source_id]]
                             for g in competition_guides.values()},
            'club_events': {g.path: fixtures[g.source_id] for g in clubs.values()},
        }
        if locale == 'ar':
            from .menu_layout import translate_navigation
            translate_navigation(payload)
        try:
            cache.set(key, payload, timeout=30)
        except (RedisError, OSError):
            pass
    return payload
