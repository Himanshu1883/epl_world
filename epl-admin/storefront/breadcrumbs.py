"""Resolve published breadcrumb edits using the same identities as the storefront router."""
from django.db.models import Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from cms.models import SitePage
from cms.pages.manual_breadcrumbs import manual_trail, localized_trail
from .models import BreadcrumbOverride, GuideEntry
from .routing import route_index


def page_path(raw):
    path = (raw or '').strip()
    if (not path.startswith('/') or path.startswith('//') or len(path) > 512
            or any(c.isspace() or ord(c) < 32 or c in '\\?#' for c in path)
            or any(part in ('.', '..') for part in path.split('/'))):
        raise ValueError('Enter the storefront path starting with /, without a query or fragment.')
    parts = path.strip('/').split('/')
    if parts[0] in ('en', 'ar'):
        parts = parts[1:]
    return '/' + '/'.join(parts)


def entity_for_path(path, routes=None):
    route = (route_index() if routes is None else routes).get(path.lstrip('/'), {})
    target = route.get('target', '')
    if route.get('kind') == 'event':
        kind, identity = 'event', target
    elif target.startswith(('clubs/', 'competitions/')):
        identity = GuideEntry.objects.filter(pk=target).values_list('source_id', flat=True).first()
        kind = 'team' if target.startswith('clubs/') else 'tournament'
    else:
        return None
    if not identity:
        return None
    return SitePage.objects.filter(page_type=SitePage.TYPE_ENTITY_DETAIL, extra__entity_kind=kind).filter(
        Q(extra__catalog_id=identity) | Q(extra__entity_id=identity) | Q(extra__event_id=identity)).first()


@api_view(['GET'])
@permission_classes([AllowAny])
def page_breadcrumbs(request):
    try:
        path = page_path(request.query_params.get('path'))
    except ValueError as exc:
        raise ValidationError(str(exc))
    trail = BreadcrumbOverride.objects.filter(pk=path).values_list('trail', flat=True).first()
    routes = None
    if trail is None and path != '/':
        routes = route_index()
        page = entity_for_path(path, routes)
        trail = manual_trail(page) if page and page.is_published else None
    if not trail and path != '/':
        if routes is None:
            routes = route_index()
        route = routes.get(path.lstrip('/'), {})
        if route.get('kind') == 'event':
            from api.models import Event
            event = Event.objects.filter(pk=route['target']).first()
            if event:
                music = route['canonical'].startswith('/en/concert/')
                football = 'football' in (event.category_name + event.parent_category_name).lower()
                hub = ('Concerts', '/concerts-tickets') if music else (
                    ('Football', '/football-tickets') if football else ('Sports', '/sports-tickets'))
                hub_ar = {'Concerts': 'الحفلات', 'Football': 'كرة القدم', 'Sports': 'الرياضة'}[hub[0]]
                trail = [{'label': 'Home', 'label_ar': 'الرئيسية', 'href': '/'},
                         {'label': hub[0], 'label_ar': hub_ar, 'href': hub[1]}]
                parent = GuideEntry.objects.filter(kind='artists' if music else 'competitions',
                    source_id=(event.performer_a_id or event.team_id_a) if music else event.tournament_id).first()
                parent_route = routes.get(parent.path) if parent else None
                if parent_route:
                    trail.append({'label': parent.name, 'href': page_path(parent_route['canonical'])})
                trail.append({'label': event.match_name, 'href': page_path(route['canonical'])})
    return Response({'data': localized_trail(trail, request.query_params.get('locale')) if trail else None},
                    headers={'Cache-Control': 'no-store'})
