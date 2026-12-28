from django.db.models import Count, Min, Max
from django.http import Http404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from api.models import Event
from cms.event_lifecycle import upcoming_events
from cms.i18n import fetch_catalog_name_map, resolve_catalog_name
from storefront.taxonomy import football_events_q


@api_view(['GET'])
@permission_classes([AllowAny])
def destinations(request, lang):
    if lang not in ('ar', 'en'):
        raise Http404
    names = fetch_catalog_name_map(lang) if lang == 'ar' else {}

    def label(value):
        return resolve_catalog_name(value, names) or value

    now = timezone.now()
    events = upcoming_events(Event.objects.filter(
        football_events_q(), match_date__gte=now), now=now).order_by()
    groups = {
        'venues': ('stadium_id',),
        'cities': ('city_name', 'country_name'),
        'countries': ('country_name',),
    }
    result = {}
    for kind, fields in groups.items():
        qs = events
        for field in fields:
            qs = qs.exclude(**{field: ''})
        annotations = {'count': Count('pk', distinct=True), 'next': Min('match_date')}
        if kind == 'venues':
            qs = qs.exclude(stadium_name='')
            annotations.update(image=Max('venue__image'), stadium_name=Max('stadium_name'),
                               city_name=Max('city_name'), country_name=Max('country_name'))
        rows = qs.values(*fields).annotate(**annotations).order_by('-count', *fields)[:12]
        result[kind] = [{
            'name': label(row.get('stadium_name') or row.get('city_name') or row['country_name']),
            'city': label(row.get('city_name', '')),
            'country': label(row['country_name']),
            'filters': {key: row[field] for key, field in (
                ('venue','stadium_id'), ('city','city_name'), ('country','country_name')
            ) if field in fields},
            'count': row['count'], 'image':row.get('image'), 'next':row['next'],
        } for row in rows]
    return Response(result)
