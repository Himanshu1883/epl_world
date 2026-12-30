"""One cached projection for the storefront proxy and sitemap, never one query per link."""
import hashlib
import re
from redis.exceptions import RedisError
from datetime import timedelta
from django.utils import timezone
from django.core.cache import caches
from django.db.models import F
from listings.models import Listing
from .seo_inventory import corrections, sale_paths, exceptions, GONE
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from cms.event_lifecycle import upcoming_events
from cms.models import BlogPost, SitePage, InventorySnapshot
from .models import PageSnapshot, GuideEntry, PublishedPath
from .public_slugs import public_slugs
from .routing import route_index


# Tab 4 names sessions by their official discipline code even when their folder changes.
SESSION = re.compile(r'-(\w{3}\d{2,3})-summer-games(?:-2028)?-tickets$')
REMOVED_SESSIONS = {match[1] for path in GONE if (match := SESSION.search(path))}


def removed_sessions(routes, live):
    result = set()
    for path,row in routes.items():
        if row['kind'] != 'event':
            continue
        dest = row['canonical'][4:]
        code = SESSION.search(dest)
        if code and code[1] in REMOVED_SESSIONS and dest not in live:
            result.add(dest)
    return sorted(result)


def build_manifest():
    routes = route_index()
    local = set(Listing.objects.filter(status=Listing.STATUS_ACTIVE,quantity__gt=F('quantity_sold')).values_list('event_id',flat=True))
    # One recent snapshot per event, without calling the supplier during a crawl.
    snapshots = {pk:(quantity,checked) for pk,quantity,checked in InventorySnapshot.objects.filter(
        captured_at__gte=timezone.now()-timedelta(minutes=15)).order_by(
            'captured_at','pk').values_list('event_id','ticket_count','captured_at')}
    sale, cities = {}, set()
    upcoming = set()
    groups = {kind:set() for kind in ('artists','clubs','sports','competitions','venues','cities')}
    for event in upcoming_events().values('pk','city_name','supplier_tickets_available','supplier_total_tickets',
            'price_start_from','inventory_checked_at','category_id','tournament_id','venue_id',
            'performer_a_id','performer_b_id','team_id_a','team_id_b','is_olympic_session'):
        key = str(event['pk'])
        upcoming.add(key)
        if event['city_name']:
            cities.add(event['city_name'].casefold())
        available = event['supplier_tickets_available']
        checked = event['inventory_checked_at']
        if key in snapshots and (not checked or snapshots[key][1] >= checked):
            count,checked = snapshots[key]
            available = count > 0
        if not (key in local or available or (available is None and
                (event['supplier_total_tickets'] or event['price_start_from'] > 0))):
            continue
        sale[key] = checked
        for kind, field in [('sports','category_id'),('competitions','tournament_id'),('venues','venue_id'),('cities','city_name')]:
            if event[field]:
                groups[kind].add(str(event[field]))
        for field in ('performer_a_id','performer_b_id','team_id_a','team_id_b'):
            if event[field]:
                for kind in ('artists','clubs'):
                    groups[kind].add(str(event[field]))
    guides = list(GuideEntry.objects.values_list('kind','source_id','path'))
    live = sale_paths(routes,sale,(g for g in guides if g[1] in groups.get(g[0],())))
    empty = {p for kind,name,p in guides if kind=='cities' and name.casefold() not in cities}
    pages = {slug.removeprefix('epl-company-'):modified for slug,modified in SitePage.objects.filter(
        slug__startswith='epl-company-',is_published=True).values_list('slug','updated_at')}
    aliases, urls, noindex = {}, {'':None,'blog':None}, []
    for slug in ('about-us','contact-us','faq','sell-your-tickets'):
        urls[slug] = pages.get(slug)
    for path,row in routes.items():
        dest = row['canonical'].removeprefix('/en/')
        if row.get('alias'):
            continue
        if path != dest:
            if not path.startswith(('events/', 'event-public/')):
                aliases[path] = dest
            continue
        if row['kind']=='event':
            # Inventory controls offers and removal exceptions, not discovery.
            if str(row['target']) in upcoming:
                urls[path] = None
        elif row['target'] in empty:
            noindex.append(path)
        else:
            urls[path] = pages.get(path)
    from .search_routes import identities
    current = identities(routes)
    for path,identity in PublishedPath.objects.values_list('path','identity'):
        if identity in current and path not in routes:
            aliases[path] = current[identity]
            if identity.startswith('clubs:'):
                for side in ('home','away'):
                    aliases[path+'/'+side] = current[identity]+'/'+side
    posts = dict(BlogPost.objects.filter(is_published=True).order_by('pk').values_list('slug','updated_at'))
    for slug,public in public_slugs(posts).items():
        urls['blog/'+public] = posts[slug]
    # Keep historical routes resolvable separately from upcoming events.
    unlisted = [path for path,row in routes.items() if path not in urls
                and row['kind']=='event' and row['canonical']=='/en/'+path]
    return dict(unlisted=unlisted, removedSessions=removed_sessions(routes,live), aliases=aliases, urls={k:v.date().isoformat() if v else '' for k,v in urls.items()},
                noindex=noindex, corrections=corrections(), exceptions=exceptions(routes,live),
                live=sorted(live))


@api_view(['GET'])
@permission_classes([AllowAny])
def crawl_manifest(request):
    from .projection_cache import read_projection
    cache = caches['storefront']
    revision = tuple(PageSnapshot.objects.order_by('key').values_list('key', 'requested_revision', 'built_revision'))
    key = 'crawl:v9:' + hashlib.sha256(repr(revision).encode()).hexdigest()
    data = read_projection(cache, key)
    needs_build = data is None
    if needs_build:
        data = build_manifest()
    if not data.get('urls') or not (data.get('unlisted') or data.get('live') or
            any(path.startswith('stadiums/') for path in data['urls'])):
        return Response({'detail': 'Catalogue not ready'}, status=503, headers={'Retry-After': '30'})
    if needs_build:
        try:
            cache.set(key, data, timeout=60)
        except (RedisError, OSError):
            pass
    return Response(data)
