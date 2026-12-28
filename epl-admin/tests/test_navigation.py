import json
from datetime import timedelta
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from api.models import Category, Event, Tournament
from storefront.models import GuideEntry
from storefront.navigation import navigation


@override_settings(CACHES={
    'default': {'BACKEND': 'django.core.cache.backends.dummy.DummyCache'},
    'storefront': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'menu-test'},
})
class NavigationTests(TestCase):
    def setUp(self):
        from django.core.cache import caches
        caches['storefront'].clear()
        self.now = timezone.now()
        self.request = RequestFactory().get('/api/public/navigation/', {'menu': 'other'})

    def event(self, name, days, category='Sports', tournament=None):
        return Event(event_id=name, match_name=name, category_name=category, tournament=tournament,
                     match_date=self.now + timedelta(days=days), synced_at=self.now)

    @patch('storefront.routing.build_route_index', side_effect=AssertionError('Full catalogue read'))
    @patch('storefront.navigation.venue_menu_backgrounds', return_value={})
    def test_other_menu_limits_rows_before_artwork_and_excludes_unrelated_events(self, artwork, _index):
        GuideEntry.objects.bulk_create([
            GuideEntry(kind=kind, path=f'{kind}/{i}', name=f'Place {i}', source_id=str(i))
            for kind in ('cities', 'venues') for i in range(9, 0, -1)
        ])
        Event.objects.bulk_create([
            self.event('past', -1), self.event('football', 1, 'Football'), self.event('concert', 1, 'Music'),
            *(self.event(str(day), day) for day in range(6, 1, -1)),
        ])
        data = json.loads(navigation(self.request).content)['data']
        artwork.assert_called_once_with([str(i) for i in range(1, 9)])
        for group in ('cities', 'venues'):
            self.assertEqual([entry['path'] for entry in data[group]], [f'{group}/{i}' for i in range(1, 9)])
        self.assertEqual(data['other_ids'], ['2', '3', '4'])
        self.assertEqual([row['event_id'] for row in data['events']], data['other_ids'])
        self.assertFalse(data['concert_ids'])

    def test_fill_remaining_spaces_with_distinct_sports_dates(self):
        sport = Category.objects.create(name='Rugby', synced_at=self.now)
        cup = Tournament.objects.create(tournament_id='cup', category=sport, synced_at=self.now)
        GuideEntry.objects.bulk_create([
            GuideEntry(kind='sports', path='sports/rugby', name='Rugby', source_id=str(sport.pk)),
            GuideEntry(kind='competitions', path='competitions/cup', name='Cup', source_id=cup.pk),
        ])
        Event.objects.bulk_create([
            self.event('other', 5), self.event('a', 1, tournament=cup),
            self.event('b', 1, tournament=cup), self.event('c', 2, tournament=cup),
        ])
        data = json.loads(navigation(self.request).content)['data']
        self.assertEqual(data['other_ids'], ['other', 'a', 'c'])
        self.assertEqual(len(data['events']), 3)

@patch('storefront.menu_layout.fetch_catalog_name_map', return_value={})
@patch('storefront.arabic_home.arabic_home_copy', return_value={})
class ArabicNavigationTests(SimpleTestCase):
    def test_shared_menu_without_seed(self, copy, names):
        from storefront.menu_layout import translate_navigation
        payload = {
            'clubs': [{'name': 'Besiktas', 'path': 'clubs/besiktas'}],
            'events': [
                {'match_name': 'Galatasaray vs Istanbul Basaksehir', 'stadium_name': 'RAMS Park',
                 'city_name': 'Istanbul', 'event_id': 'abc', 'slug': 'match'},
                {'match_name': 'Day 2 Saturday Ticket England vs Australia 3rd Rothesay Ashes Series',
                 'stadium_name': 'Trent Bridge'},
            ],
        }
        translate_navigation(payload)
        self.assertEqual(payload['clubs'][0], {'name': 'بشكتاش', 'path': 'clubs/besiktas'})
        football, cricket = payload['events']
        self.assertIn('إسطنبول باشاك شهير', football['match_name'])
        self.assertEqual(football['stadium_name'], 'رامس بارك')
        self.assertEqual((football['slug'], football['event_id']), ('match', 'abc'))
        self.assertEqual(cricket['stadium_name'], 'ملعب ترينت بريدج')
        self.assertIn('إنجلترا ضد أستراليا', cricket['match_name'])
        self.assertIn('المباراة 3، اليوم 2 (السبت)', cricket['match_name'])

    def test_formats_and_editor_priority(self, copy, names):
        from storefront.menu_layout import translator
        copy.return_value = {'besiktas': 'اسم مخصص'}
        translate = translator()
        self.assertEqual(translate('Besiktas vs Genclerbirligi'), 'اسم مخصص ضد غنتشلربيرليغي')
        self.assertEqual(translate('Football (Soccer) FBL07 Summer Games 2028'),
                         'كرة القدم · الألعاب الصيفية 2028 · FBL07')
        self.assertEqual(translate('2nd Pool C vs 2nd Pool F R16 M1'),
                         'وصيف المجموعة C ضد وصيف المجموعة F – دور الـ16، المباراة 1')
        self.assertNotRegex(translate("Wimbledon 2027: Day 2 - Men's & Ladies' 1st Round"), '[a-zA-Z]')
