import django_filters
from django.db.models import Q

from api.models import Event
from api.services.search import event_search_q


class EventFilterSet(django_filters.FilterSet):
    tournament_id = django_filters.CharFilter(field_name='tournament_id_external', lookup_expr='exact')
    category_id = django_filters.NumberFilter(field_name='category_id')
    parent_category_id = django_filters.NumberFilter(field_name='category__parent_id')
    sport = django_filters.ChoiceFilter(choices=[('football', 'Football')], method='filter_sport')
    team_id = django_filters.CharFilter(method='filter_team_id')
    venue_id = django_filters.CharFilter(field_name='venue_id')
    stadium_id = django_filters.CharFilter(field_name='stadium_id', lookup_expr='exact')
    event_type = django_filters.CharFilter(field_name='event_type', lookup_expr='iexact')
    category_name = django_filters.CharFilter(field_name='category_name', lookup_expr='icontains')
    subcategory_name = django_filters.CharFilter(field_name='subcategory_name', lookup_expr='icontains')
    tournament_name = django_filters.CharFilter(field_name='tournament_name', lookup_expr='icontains')
    destination_city = django_filters.CharFilter(field_name='city_name', lookup_expr='iexact')
    destination_country = django_filters.CharFilter(field_name='country_name', lookup_expr='iexact')
    country_name = django_filters.CharFilter(method='filter_destination')
    city_name = django_filters.CharFilter(method='filter_destination')
    match_date_after = django_filters.DateTimeFilter(field_name='match_date', lookup_expr='gte')
    match_date_before = django_filters.DateTimeFilter(field_name='match_date', lookup_expr='lte')
    search = django_filters.CharFilter(method='filter_search')
    tickets_available = django_filters.ChoiceFilter(
        choices=[('1', 'Available tickets'), ('true', 'Available tickets'),
                 ('0', 'All events'), ('false', 'All events')], method='filter_tickets_available')

    def filter_sport(self, queryset, name, value):
        from storefront.taxonomy import football_events_q
        return queryset.filter(football_events_q())

    def filter_tickets_available(self, queryset, name, value):
        if value in ('1', 'true'):
            from api.services.ticket_availability import events_with_tickets
            return events_with_tickets(queryset)
        return queryset

    class Meta:
        model = Event
        fields = []

    def arabic_matches(self, value):
        if getattr(self.request, 'locale', None) != 'ar' or not any('\u0600' <= char <= '\u06ff' for char in value):
            return None
        from cms.models import LocaleString
        return LocaleString.objects.filter(locale='ar', value__icontains=value).order_by()

    def filter_search(self, queryset, name, value):
        if not value:
            return queryset
        query = event_search_q(value)
        translated = self.arabic_matches(value)
        if translated is not None:
            event_ids = translated.filter(object_type='api.event',
                field_name__in=('match_name', 'team_name_a', 'team_name_b', 'stadium_name', 'city_name')).values('object_id')
            query |= Q(pk__in=event_ids)
            for slug in self.arabic_catalog_names(value):
                query |= event_search_q(slug.replace('-', ' '))
        return queryset.filter(query)

    @staticmethod
    def arabic_catalog_names(value):
        import re
        from cms.i18n import fetch_catalog_name_map

        def normalize(text):
            text = re.sub('[\u064b-\u065f\u0640]', '', text)
            return text.translate(str.maketrans('أإآٱى', 'ااااي'))

        needle = normalize(value)
        if not needle:
            return []
        matches = [(slug, normalize(label)) for slug, label in fetch_catalog_name_map('ar').items()
                   if len(slug) <= 100 and needle in normalize(label)]
        matches.sort(key=lambda pair: (pair[1] != needle, len(pair[1]), pair[0]))
        return [slug for slug, _ in matches[:20]]

    def filter_destination(self, queryset, name, value):
        match = f'{name}__icontains'
        query = Q(**{match: value})
        translated = self.arabic_matches(value)
        if translated is not None:
            for slug in self.arabic_catalog_names(value):
                query |= Q(**{match: slug.replace('-', ' ')})
        return queryset.filter(query)

    def filter_team_id(self, queryset, name, value):
        return queryset.filter(Q(team_id_a=value) | Q(team_id_b=value)
                               | Q(performer_a_id=value) | Q(performer_b_id=value))


class CmsEventFilterSet(EventFilterSet):
    """All-events CMS controls; combined before counting and pagination."""
    date_from = django_filters.DateFilter(method='filter_start_date')
    date_to = django_filters.DateFilter(method='filter_start_date')
    city = django_filters.CharFilter(field_name='city_name', lookup_expr='iexact')
    country = django_filters.CharFilter(field_name='country_name', lookup_expr='iexact')
    location = django_filters.CharFilter(method='filter_location')
    team = django_filters.CharFilter(method='filter_team')

    def filter_start_date(self, queryset, name, value):
        # Callers may provide a catalogue queryset without lifecycle annotations.
        from django.db.models.functions import Coalesce
        if 'lifecycle_start' not in queryset.query.annotations:
            queryset = queryset.annotate(lifecycle_start=Coalesce('seo_lifecycle__start', 'match_date'))
        lookup = 'gte' if name == 'date_from' else 'lte'
        return queryset.filter(**{f'lifecycle_start__date__{lookup}': value})

    def filter_location(self, queryset, name, value):
        return queryset.filter(Q(city_name__icontains=value) | Q(country_name__icontains=value) | Q(stadium_name__icontains=value))

    def filter_team(self, queryset, name, value):
        return queryset.filter(Q(team_name_a__icontains=value) | Q(team_name_b__icontains=value))
