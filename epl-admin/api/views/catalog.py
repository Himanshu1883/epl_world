from rest_framework import mixins, viewsets
from rest_framework.permissions import AllowAny

from api.serializers.localized import LocaleContextMixin
from api.models import Category, Performer, Venue
from api.pagination import StandardPagination
from api.serializers import CategorySerializer, PerformerSerializer, VenueSerializer


class CategoryViewSet(
    LocaleContextMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    translation_object_type = 'api.category'
    queryset = Category.objects.select_related('parent').prefetch_related('children').all()
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    pagination_class = StandardPagination

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.query_params.get('parents_only') == '1':
            return queryset.filter(parent__isnull=True)
        parent_id = self.request.query_params.get('parent')
        if parent_id:
            return queryset.filter(parent_id=parent_id)
        return queryset


class VenueViewSet(
    LocaleContextMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    translation_object_type = 'api.venue'
    queryset = Venue.objects.all()
    serializer_class = VenueSerializer
    lookup_field = 'venue_id'
    permission_classes = [AllowAny]
    pagination_class = StandardPagination


class PerformerViewSet(
    LocaleContextMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    translation_object_type = 'api.performer'
    queryset = Performer.objects.all()
    serializer_class = PerformerSerializer
    lookup_field = 'performer_id'
    permission_classes = [AllowAny]
    pagination_class = StandardPagination

    def list(self, request, *args, **kwargs):
        build = super().list
        if request.query_params.get('kind') != 'football-clubs':
            return build(request, *args, **kwargs)
        from api.services.public_read_cache import cached_public_response, public_read_key
        return cached_public_response(public_read_key(request, 'football-clubs'),
                                      lambda: build(request, *args, **kwargs),
                                      fresh=30, stale=0, wait_seconds=1)

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.query_params.get('kind') != 'football-clubs':
            return queryset
        from django.db.models import Q
        from api.models import Event
        from cms.event_lifecycle import upcoming_events
        from storefront.taxonomy import football_events_q

        fixtures = upcoming_events(Event.objects.filter(football_events_q())).order_by()
        tournament_id = self.request.query_params.get('tournament_id')
        if tournament_id:
            fixtures = fixtures.filter(tournament_id_external=tournament_id)
        return queryset.exclude(name='').exclude(name__iregex=r'^(?:[123] *[A-Z](?:/[A-Z])*|[A-Z][0-9])$').filter(
            Q(pk__in=fixtures.values('performer_a_id')) | Q(pk__in=fixtures.values('performer_b_id'))
            | Q(pk__in=fixtures.values('team_id_a')) | Q(pk__in=fixtures.values('team_id_b'))
        ).order_by('name', 'pk')

    def get_object(self):
        if self.request.query_params.get('lookup') != 'slug':
            return super().get_object()
        from django.http import Http404
        from cms.slugs import storefront_slugify

        slug = self.kwargs['performer_id'].lower()
        for performer in self.get_queryset().only('pk', 'name'):
            if storefront_slugify(performer.name).removesuffix('-tickets') + '-tickets' == slug:
                return performer
        raise Http404
