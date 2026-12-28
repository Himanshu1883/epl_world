from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from storefront.routing import build_route_index


class ConcertRoutes(SimpleTestCase):
    def test_artist_and_multiple_shows(self):
        guide = SimpleNamespace(kind='artists', source_id='artist', name='Kanye West',
                                path='artists/kanye-west')
        shows = [SimpleNamespace(pk=str(i), external_numeric_id=None, performer_a_id='artist',
                                 team_id_a=None, performer_b_id=None, team_id_b=None,
                                 match_name=guide.name, match_date=datetime(2027, 1, 4, tzinfo=timezone.utc))
                 for i in range(3)]
        with (
            patch('api.models.Event.objects') as events,
            patch('api.models.Performer.objects') as performers,
            patch('api.models.Tournament.objects'),
            patch('api.models.Category.objects'),
            patch('storefront.routing.GuideEntry.objects') as guides,
            patch('storefront.routing.EventPublicId.objects'),
            patch('cms.models.SitePage.objects'),
            patch('cms.event_lifecycle.upcoming_events', return_value=shows),
            patch('cms.pages.event_slug.event_storefront_slug', return_value='kanye-west-tickets'),
        ):
            performers.in_bulk.return_value = {}
            guides.order_by.return_value = [guide]
            events.select_related.return_value.order_by.return_value = shows
            events.filter.return_value.values_list.return_value = [s.pk for s in shows]
            routes = build_route_index()
            guides.order_by.return_value = []
            performers.in_bulk.return_value = {'artist': SimpleNamespace(name=guide.name)}
            shows[0].match_name = 'Kanye West live in London'
            fresh = build_route_index()
            self.assertEqual(fresh['events/0']['canonical'], '/en/concert/kanye-west-tickets')
        self.assertEqual(routes['artists/kanye-west']['canonical'], '/en/kanye-west-tickets')
        base = 'concert/kanye-west-tickets'
        self.assertEqual(routes[base]['target'], '0')
        for show in shows:
            url = routes['events/' + show.pk]['canonical']
            self.assertNotIn('/event/', url)
            self.assertEqual(routes[url[4:]]['target'], show.pk)
            self.assertEqual(routes[base + '/event/' + show.pk]['canonical'], url)
