"""Read-only metadata for the actual storefront routes; no catalog writes or supplier calls."""
import json
from urllib.parse import urlsplit
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from cms.models import SitePage
from cms.seo import absolute_url, plain, page_config, build_page_seo
from cms.seo_routes import first_entity_page, page_for_path, is_private_path
from cms.event_seo import event_schema, event_schema_type, event_sport, venue_schema_facts, venue_schema_type
from .models import GuideEntry, PageSnapshot, BreadcrumbOverride
from .breadcrumbs import page_path
from .routing import route_index, DIRECTORIES

LABELS = {'events': 'Events', 'competitions': 'Competitions', 'clubs': 'Football clubs',
          'artists': 'Concerts', 'sports': 'Sports', 'cities': 'Cities', 'venues': 'Venues'}
AR_LABELS = {'events': 'الفعاليات', 'competitions': 'البطولات', 'clubs': 'أندية كرة القدم',
             'artists': 'الحفلات', 'sports': 'الرياضات', 'cities': 'المدن', 'venues': 'الملاعب'}
KINDS = {'clubs': 'team', 'artists': 'artist', 'competitions': 'tournament', 'venues': 'venue', 'cities': 'city', 'sports': 'category'}


def build_storefront_seo(path, locale='en'):
    from api.models import Event, Venue
    from cms.pages.manual_breadcrumbs import manual_trail, localized_trail
    from cms.i18n import fetch_catalog_name_map, localize_display_label
    from .discovery import filtered_events
    routes = route_index()
    route = routes.get(path.strip('/'), {})
    private = is_private_path(path)
    target = route.get('target', '')
    guide = GuideEntry.objects.filter(pk=target).first() if route.get('kind') == 'guide' else None
    home = SitePage.homepage()
    config = page_config(home) if home else {}
    snapshot = PageSnapshot.objects.filter(pk='en/layout').first()
    site = json.loads(bytes(snapshot.body)).get('data', {}).get('site', {}) if snapshot and snapshot.body else {}
    # Production identity is supplied by frontend configuration when rendered.
    base = 'https://tickets.eplworld.com'
    def url(value):
        if not value:
            return ''
        parts = urlsplit(str(value))
        if parts.netloc and parts.hostname not in ('eplworld.com', 'tickets.eplworld.com', '1boxoffice.com', 'www.1boxoffice.com', 'localhost', '127.0.0.1'):
            return absolute_url(value)
        stem = parts.path.strip('/')
        if stem.split('/')[0] in ('en', 'ar'):
            stem = stem.partition('/')[2]
        canonical = routes.get(stem, {}).get('canonical', '/en/' + stem)
        return base + canonical.replace('/en', '/' + locale, 1).rstrip('/')
    canonical = url(route.get('canonical') or path)
    brand = site.get('brand_name') or 'EPL World'
    guide_paths = {(g.kind, g.source_id): g.path for g in GuideEntry.objects.all()}
    def entity_url(kind, identity):
        path = guide_paths.get(({'team': 'clubs', 'artist': 'artists', 'venue': 'venues'}.get(kind, kind), str(identity)))
        return url('/' + path) if path else ''
    names = fetch_catalog_name_map(locale) if locale == 'ar' else {}
    def label(value):
        return localize_display_label(value, locale, names) if names else value
    page = None
    event = None
    if route.get('kind') == 'event':
        event = Event.objects.select_related('venue', 'performer_a', 'performer_b', 'seo_lifecycle', 'category__parent__parent').filter(pk=target).first()
        page = first_entity_page(('event',), target)
    elif guide:
        page = first_entity_page((KINDS[guide.kind],), guide.source_id)
    elif path == '/':
        page = home
    else:
        page = SitePage.objects.filter(slug='epl-company-' + path.strip('/'), is_published=True).first() or page_for_path(path)
    event_name = event.match_name if event else ''
    if event and locale == 'ar':
        from cms.arabic_event_names import arabic_event_name, normalize_arabic_event_name
        from cms.i18n import fetch_translation_map
        translations = fetch_translation_map('api.event', [event.pk], locale)
        reviewed = translations.get(('api.event', str(event.pk), 'match_name'))
        event_name = normalize_arabic_event_name(event_name, reviewed) if reviewed else arabic_event_name(event_name, names)
    title = (event_name if event else label(guide.name) if guide else
             (site.get('seo_title') if path == '/' else (page.seo_title or page.title) if page else
              (AR_LABELS if locale == 'ar' else LABELS).get(target, path.strip('/').replace('-', ' ').title())))
    description = site.get('seo_description') or 'Explore football, concerts and live event tickets with ' + brand + '.'
    if event:
        description = f'{event_name} — {label(event.stadium_name)}. Explore ticket availability and seating options with {brand}.'
    elif guide:
        description = f'Explore {label(guide.name)} events, dates, venues and ticket availability with {brand}.'
    image = (event.bg_image if event else guide.image if guide else '') or site.get('football_image') or site.get('logo', '')
    robots = 'noindex, nofollow' if is_private_path(path) else ''
    graph = []
    if page and page.is_published and not private:
        from cms.api.seo_views import _content_projection
        payload = _content_projection(page, locale)
        payload['sections'] = []
        seo = build_page_seo(page, payload)
        # Preserve reviewed CMS copy and indexing controls; route identity belongs to the storefront.
        title = plain(seo.get('title')) or title
        description = plain(seo.get('description')) or description
        image = seo.get('open_graph', {}).get('image') or seo.get('image_url') or image
        # Read explicit publisher controls, not dormant CMS editorial-readiness flags.
        own = (page.extra or {}).get('seo', {})
        if own.get('index') is False:
            robots = 'noindex, follow' if own.get('follow', True) else 'noindex, nofollow'
        graph = [node for node in (seo.get('structured_data') or {}).get('@graph', [])
                 if node.get('@type') not in ('Organization', 'WebSite', 'WebPage') and not node.get('@type', '').endswith('Event')]
    if path == '/':
        title = site.get('seo_title') or brand
        description = site.get('seo_description') or description
    for node in graph:
        if guide and node.get('@id', '').endswith('#entity'):
            node.update({'@id': canonical + '#entity', 'url': canonical, 'name': label(guide.name)})
    if private:
        title = 'Order Confirmation' if path.startswith('/confirmation') else 'Secure Checkout' if path.startswith('/checkout') else 'Track order' if path.startswith('/track-order') else 'Account'
        description = 'Manage your EPL World booking securely.'
        graph = []
    title = title.replace('1BoxOffice', brand).replace('1boxoffice', brand)
    description = description.replace('1BoxOffice', brand).replace('1boxoffice', brand)
    image = absolute_url(image, base)
    if image and urlsplit(image).path.lower().endswith('.svg'):
        image = absolute_url(site.get('football_image') or site.get('logo'), base)
    org_id, site_id = base + '/#organization', base + '/#website'
    organization = {'@type': 'Organization', '@id': org_id, 'name': config.get('organization_name') or brand, 'url': base}
    for field, key in (('legal_name', 'legalName'), ('company_phone', 'telephone'), ('company_email', 'email'), ('company_address', 'address')):
        if config.get(field):
            organization[key] = config[field]
    logo = absolute_url(config.get('organization_logo') or site.get('logo'), base)
    if logo:
        organization['logo'] = logo
    profiles = [value for value in config.get('same_as', []) if absolute_url(value)]
    if profiles:
        organization['sameAs'] = profiles
    graph[:0] = [organization, {'@type': 'WebSite', '@id': site_id, 'name': brand, 'url': base, 'publisher': {'@id': org_id}}]
    webpage = {'@type': 'WebPage', '@id': canonical + '#webpage', 'url': canonical, 'name': title,
               'description': description, 'inLanguage': locale, 'isPartOf': {'@id': site_id}}
    graph.append(webpage)
    trail = [{'label': 'الرئيسية' if locale == 'ar' else 'Home', 'href': '/' + locale}]
    def add_crumb(name, href):
        if name and href and url(href) not in [url(row['href']) for row in trail]:
            trail.append({'label': label(name), 'href': href})
    if event:
        schema_type = event_schema_type(event)
        category = 'Concerts' if schema_type == 'MusicEvent' else 'Football' if schema_type == 'SportsEvent' and event_sport(event) == 'Football' else 'Sports' if schema_type == 'SportsEvent' else 'Events'
        category_path = {'Football': 'football-tickets', 'Concerts': 'concerts-tickets', 'Sports': 'sports-tickets', 'Events': 'advance-search'}[category]
        add_crumb(category, '/' + category_path)
        competition = GuideEntry.objects.filter(kind='competitions', source_id=event.tournament_id).first()
        if competition and schema_type == 'SportsEvent':
            add_crumb(competition.name, '/' + competition.pk)
        node = event_schema(event, canonical, locale=locale, image=image, description=description, entity_url=entity_url)
        graph.append(node)
        webpage['mainEntity'] = {'@id': node['@id']}
    elif guide or target in LABELS:
        if guide:
            parent = guide.kind
            add_crumb((AR_LABELS if locale == 'ar' else LABELS)[parent], '/' + DIRECTORIES[parent])
        # ItemList uses the same first window and order as the unfiltered visible listing.
        rows = []
        if guide or target == 'events':
            for item in filtered_events(guide).order_by('lifecycle_start', 'pk')[:20]:
                item_route = routes.get('events/' + str(item.pk))
                if item_route:
                    rows.append({'@type': 'ListItem', 'position': len(rows) + 1,
                                 'item': event_schema(item, url(item_route['canonical']), locale=locale, image=absolute_url(site.get('football_image') or site.get('logo'), base), entity_url=entity_url)})
        else:
            for item in GuideEntry.objects.filter(kind=target).order_by('name', 'pk')[:20]:
                rows.append({'@type': 'ListItem', 'position': len(rows) + 1, 'name': label(item.name), 'url': url('/' + item.pk)})
        graph.append({'@type': 'ItemList', '@id': canonical + '#list', 'itemListElement': rows, 'numberOfItems': len(rows)})
        if guide and guide.kind == 'venues' and not any(node.get('@type') in ('StadiumOrArena', 'Place', 'MusicVenue') for node in graph):
            venue = Venue.objects.filter(pk=guide.source_id).first()
            graph.append({'@type': venue_schema_type(guide.name), '@id': canonical + '#entity', 'name': label(guide.name), 'url': canonical, **venue_schema_facts(venue)})
    if path != '/':
        add_crumb(event.match_name if event else guide.name if guide else title, canonical)
    override = BreadcrumbOverride.objects.filter(pk=path).values_list('trail', flat=True).first()
    override = override or (manual_trail(page) if page and page.is_published else None)
    if override:
        trail = localized_trail(override, locale)
    crumbs = [{'@type': 'ListItem', 'position': i + 1, 'name': row['label'], 'item': url(row['href'])}
              for i, row in enumerate(trail) if row.get('label') and row.get('href')]
    graph.append({'@type': 'BreadcrumbList', '@id': canonical + '#breadcrumbs', 'itemListElement': crumbs})
    webpage['breadcrumb'] = {'@id': canonical + '#breadcrumbs'}
    def normalize(value):
        if isinstance(value, list):
            return [normalize(child) for child in value]
        if not isinstance(value, dict):
            return value
        result = {}
        for key, child in value.items():
            if child is None or child == '' or (child == [] and key != 'itemListElement'):
                continue
            if isinstance(child, str) and child in (org_id, site_id, base):
                result[key] = child
                continue
            if key in ('url', '@id', 'item') and isinstance(child, str) and child.startswith(('http', '/')):
                parts = urlsplit(child)
                child = url(child) + ('#' + parts.fragment if parts.fragment else '')
            result[key] = normalize(child)
        return result
    return {'title': title, 'description': description, 'image': image, 'canonical': canonical,
            'locale': locale, 'robots': robots, 'structuredData': {'@context': 'https://schema.org', '@graph': normalize(graph)}}


@api_view(['GET'])
@permission_classes([AllowAny])
def storefront_seo(request):
    try:
        path = page_path(request.query_params.get('path', '/'))
    except ValueError as exc:
        raise ValidationError(str(exc))
    locale = request.query_params.get('locale', 'en')
    if locale not in ('en', 'ar'):
        raise ValidationError('Unsupported locale.')
    from cms.derived_cache import cached_value
    from cms.public_cache import content_cache_version
    from django.core.cache import cache
    data = cached_value('storefront-seo-v1', [path, locale, content_cache_version(), cache.get('cms:inventory:wire-version', 0)],
                        lambda: build_storefront_seo(path, locale), ttl=15)
    return Response({'data': data}, headers={'Cache-Control': 'no-store'})
