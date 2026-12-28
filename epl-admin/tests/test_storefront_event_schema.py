from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from cms.event_seo import public_offer, schema_organizer


class StorefrontEventSchemaTests(SimpleTestCase):
    def setUp(self):
        self.event = SimpleNamespace(currency='GBP', ticket_sale_start=None,
                                     organizer_name='', organizer_url='')
        self.snapshot = {'state': 'live', 'currencies': {'GBP': {
            'minimum_price': '35.00', 'maximum_price': '90.00',
            'fees_included': True, 'listing_count': 3}}}

    @patch('cms.event_lifecycle.public_state', return_value={'can_purchase': True})
    def test_verified_offer_includes_only_known_dates(self, state):
        offer = public_offer(self.event, self.snapshot)
        self.assertEqual((offer['priceCurrency'], offer['lowPrice'], offer['highPrice']), ('GBP', '35.00', '90.00'))
        self.assertNotIn('validFrom', offer)
        self.event.ticket_sale_start = datetime(2026, 5, 1, 12, tzinfo=timezone.utc)
        self.assertEqual(public_offer(self.event, self.snapshot)['validFrom'], '2026-05-01T12:00:00+00:00')
        self.snapshot['currencies']['GBP']['fees_included'] = False
        self.assertIsNone(public_offer(self.event, self.snapshot))

    @patch('cms.event_lifecycle.public_state', return_value={'can_purchase': False})
    def test_blocked_or_stale_inventory_has_no_offer(self, state):
        self.assertIsNone(public_offer(self.event, self.snapshot))
        self.snapshot['state'] = 'stale'
        state.return_value = {'can_purchase': True}
        self.assertIsNone(public_offer(self.event, self.snapshot))

    def test_organizer_requires_a_name_and_optional_absolute_url(self):
        self.assertIsNone(schema_organizer(self.event))
        self.event.organizer_name = 'Event promoter'
        self.event.organizer_url = 'event-promoter'
        self.assertEqual(schema_organizer(self.event), {'@type': 'Organization', 'name': 'Event promoter'})


class VenueRouteTests(SimpleTestCase):
    def test_retired_and_restored_paths(self):
        from storefront.seo_inventory import GONE
        self.assertNotIn('/en/stadiums/estadio-mestalla-tickets', GONE)
        self.assertNotIn('/ar/ligue1/lyon-vs-lens-tickets', GONE)
        self.assertIn('/en/1b-tickets/away', GONE)
        self.assertIn('/en/d1-tickets', GONE)

    @patch('storefront.routing.route_index')
    def test_only_publish_resolved_stadium_urls(self, routes):
        from storefront.routing import decorate
        url = '/en/stadiums/estadio-mestalla-tickets'
        routes.return_value = {
            'venues/estadio-mestalla': {'kind': 'guide', 'canonical': url},
            'events/1': {'kind': 'event', 'canonical': '/en/test-tickets'},
        }
        for name, expected in [('Estadio Mestalla', url), ('Unmapped venue', None)]:
            event = {'event_id': '1', 'stadium_name': 'ملعب مستايا',
                     'schema_venue': {'name': name, '@id': 'https://uat.tixtransfer.com/old#entity', 'url': '/en/venue-guide-old-tickets'}}
            decorate(data={'events': [event]})
            self.assertEqual(event['schema_venue'].get('url'), expected)
            self.assertNotIn('@id', event['schema_venue'])
            self.assertEqual(event['schema_venue']['name'], name)

class EventTimeTests(SimpleTestCase):
    def test_supplier_wall_time_and_editorial_instant(self):
        from cms.event_seo import schema_start, reviewed_artist_type
        event = SimpleNamespace(country_name='United Arab Emirates', city_name='Abu Dhabi',
                                seo_lifecycle=None, match_time='19:00')
        start = datetime(2027, 1, 2, 19, tzinfo=timezone.utc)
        self.assertEqual(schema_start(event, start, None).isoformat(), '2027-01-02T19:00:00+04:00')
        self.assertEqual(schema_start(event, start.replace(hour=15), None).hour, 19)
        event.seo_lifecycle = SimpleNamespace(start=start)
        self.assertEqual(schema_start(event, start, None).hour, 23)
        event.seo_lifecycle = None
        event.country_name = 'Australia'
        event.city_name = 'Perth'
        event.match_time = '18:45'
        self.assertEqual(schema_start(event, start.replace(hour=0), None).isoformat(), '2027-01-02T18:45:00+08:00')
        event.country_name = 'GB'
        event.city_name = 'Manchester'
        self.assertEqual(schema_start(event, start.replace(month=6, hour=0), None).isoformat(), '2027-06-02T18:45:00+01:00')
        self.assertEqual(reviewed_artist_type(SimpleNamespace(name='Oasis', storefront_href='/oasis-tickets')), 'MusicGroup')
        artist = SimpleNamespace(name='Kanye West', storefront_href='/kanye-west-tickets')
        self.assertEqual(reviewed_artist_type(artist), 'Person')


class PublishedEventTests(TestCase):
    def test_ticket_header_and_cms_share_confirmed_event_facts(self):
        from api.models import Event
        from api.views.events import EventViewSet
        from cms.event_seo import event_schema
        from cms.models import EventLifecycle, SitePage
        from dashboard.event_editor import event_editor_context
        from dashboard.forms import EventCatalogEditForm
        from rest_framework.test import APIRequestFactory

        event = Event.objects.create(
            event_id='schema-test', match_name='Example concert', organizer_name='Promoter',
            ticket_sale_start=datetime(2026, 5, 1, 12, tzinfo=timezone.utc),
            match_date=datetime(2037, 1, 2, 19, tzinfo=timezone.utc),
            city_name='Abu Dhabi', match_time='19:00', stadium_name='Arena')
        EventLifecycle.objects.create(event=event, end=datetime(2037, 1, 2, 18, tzinfo=timezone.utc))
        photo = 'https://example.org/event-1600.webp'
        SitePage.objects.create(slug='schema-test', is_published=True, seo_image_url=photo,
                                extra={'entity_kind': 'event', 'catalog_id': event.pk})
        groups = event_editor_context(EventCatalogEditForm(instance=event))['field_groups']
        fields = {f.name for group in groups for f in group['fields']}
        self.assertTrue({'organizer_name', 'organizer_url', 'ticket_sale_start'} <= fields)
        request = APIRequestFactory().get('/api/events/schema-test/', {'view': 'ticket-header'})
        snapshot = {'state': 'live', 'captured_at': '2026-12-01T12:00:00Z', 'currencies': {
            'AED': {'fees_included': True, 'minimum_price': '50.00'}}}
        with patch('cms.event_seo.summaries', return_value={event.pk: snapshot}):
            response = EventViewSet.as_view({'get': 'retrieve'})(request, event_id=event.pk)
            header = response.data.get('data', response.data)
            node = event_schema(event, 'https://www.tixtransfer.com/en/concert/example-tickets')
        from storefront.discovery import filtered_events, listing_facts, listing_artwork
        row = filtered_events(None).get(pk=event.pk)
        artwork = listing_artwork([event.pk])
        with self.assertNumQueries(0):
            facts = listing_facts(row, 'MusicEvent', artwork)
        self.assertEqual(facts['schema_image'], photo)
        self.assertEqual(facts['schema_start'], header['schema_start'])
        self.assertEqual(header['schema_image'], photo)
        self.assertEqual(header['organizer']['name'], 'Promoter')
        self.assertEqual(header['schema_start'], '2037-01-02T19:00:00+04:00')
        self.assertEqual(header['schema_start'], node['startDate'])
        self.assertEqual(header['lifecycle']['end'], node['endDate'])
        self.assertEqual(node['offers']['validFrom'], event.ticket_sale_start.isoformat())
        self.assertNotIn('price', node['offers'])


class SchemaParityTests(TestCase):
    def test_australian_wall_clocks_across_dst_transition(self):
        from cms.event_seo import schema_start
        for city, day, expected in [
            ('Burswood', 2, '+08:00'), ('Brisbane', 3, '+10:00'), ('Townsville', 10, '+10:00'),
            ('Docklands', 2, '+10:00'), ('Docklands', 3, '+11:00'), ('Sydney', 4, '+11:00'),
            ('Broadmeadow', 8, '+11:00'), ('Moore Park Beach', 9, '+11:00'),
            ('Adelaide', 2, '+09:30'), ('Adelaide', 3, '+10:30'),
        ]:
            with self.subTest(city=city, day=day):
                event = SimpleNamespace(country_name='Australia', city_name=city, match_time='13:15',
                                        seo_lifecycle=None, stadium_name='Sydney Football Stadium'
                                        if city == 'Moore Park Beach' else '')
                start = datetime(2027, 10, day, 13, 15, tzinfo=timezone.utc)
                self.assertEqual(schema_start(event, start, timezone.utc).isoformat(),
                                 f'2027-10-{day:02d}T13:15:00{expected}')

    def test_stage_identities_in_both_locales(self):
        from api.models import Event, Performer
        from cms.event_seo import event_seo_facts
        from storefront.discovery import filtered_events, listing_facts
        for name, category in [('Janet Jackson', 'Concert'), ('Ms. Lauryn Hill', 'Concert'), ('Max Amini', 'Comedy')]:
            artist = Performer.objects.create(performer_id=name, name=name)
            event = Event.objects.create(event_id=name, performer_a=artist, match_name=name,
                                         category_name=category, match_date=datetime(2037, 1, 2, tzinfo=timezone.utc))
            row = filtered_events(None).get(pk=event.pk)
            kind = 'MusicEvent' if category == 'Concert' else 'ComedyEvent'
            with self.assertNumQueries(0):
                card = listing_facts(row, kind, {})
            self.assertEqual(card['schema_performers'], [{'@type': 'Person', 'name': name}])
            for locale in ('ar', 'en'):
                facts = event_seo_facts(row, locale)
                self.assertEqual(facts['schema_type'], kind)
                self.assertEqual(facts['schema_performers'][0]['@type'], 'Person')

    def test_fallbacks_preserve_explicit_zones_and_unknown_locations(self):
        from zoneinfo import ZoneInfo
        from cms.schema_zones import venue_zone
        for country, city, stadium, expected in [
            ('United States', '', 'San José Stadium', 'America/Los_Angeles'),
            ('United States', 'Oklahoma City', '', 'America/Chicago'),
            ('United States', 'Foxborough', '', 'America/New_York'),
            ('Spain', 'Madrid', '', 'Europe/Madrid'),
            ('Spain', 'Las Palmas', '', 'Atlantic/Canary'),
            ('United Kingdom', 'London', 'Wembley Stadium', 'Europe/London'),
            ('Canada', 'London', '', 'UTC'),
        ]:
            event = SimpleNamespace(country_name=country, city_name=city, stadium_name=stadium)
            self.assertEqual(str(venue_zone(event, timezone.utc)), expected)
            event.venue = SimpleNamespace(timezone='America/Toronto')
            self.assertEqual(venue_zone(event, timezone.utc), ZoneInfo('America/Toronto'))
