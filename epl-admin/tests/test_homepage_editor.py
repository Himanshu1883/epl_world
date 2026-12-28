from datetime import timedelta
from unittest.mock import patch

from django.contrib.messages.storage.fallback import FallbackStorage
from django.test import RequestFactory, TestCase, override_settings
from django.urls import resolve, reverse
from django.utils import timezone

from api.models import Event, User
from cms.models import SectionItem
from dashboard.storefront_homepage import CardForm, catalogue, event_prices, homepage_sections
from storefront.builders import build
from storefront.homepage import SECTIONS, ensure_section
from storefront.jobs import rebuild_pending
from storefront.models import GuideEntry


@override_settings(CACHES={
    'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'homepage-price-test'},
    'storefront': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'homepage-editor-test'},
})
class HomepageEditorTests(TestCase):
    def setUp(self):
        from django.core.cache import caches
        caches['default'].clear()
        caches['storefront'].clear()
        self.url = reverse('dashboard:storefront-homepage')
        self.factory = RequestFactory()
        self.now = timezone.now()
        Event.objects.bulk_create([
            *(self.event('empty-' + str(i), 1, 0) for i in range(25)),
            self.event('sold', 2, 75, available=False),
            self.event('no-confirmation', 2, 75, available=None),
            self.event('past', -1, 5),
            self.event('football', 3, 90),
            self.event('music', 4, 35, 'Concerts'),
            self.event('rugby', 5, 60, 'Sports'),
        ])

    def event(self, name, days, price, kind='Football', available=True):
        return Event(event_id=name, match_name=name, category_name=kind, currency='GBP',
                     supplier_tickets_available=available, price_start_from=price,
                     stadium_name='The ground', city_name='Leeds', synced_at=self.now,
                     match_date=self.now + timedelta(days=days))

    def post(self, **fields):
        request = self.factory.post(self.url, {'section': 'trending', **fields})
        request.resolver_match = resolve(self.url)
        request.session = {}
        request._messages = FallbackStorage(request)
        with patch('dashboard.auth.get_dashboard_user', return_value=User(role=User.ROLE_ADMIN)):
            return homepage_sections(request)

    def manual_section(self, key, refs):
        section = ensure_section(key)
        section.extra = {'mode': 'manual'}
        section.save()
        for index, ref in enumerate(refs):
            SectionItem.objects.create(section=section, title=ref, sort_order=index * 10,
                                       extra={'ref': ref})
        return section

    def test_picker_orders_only_results_by_price_and_keeps_selected_order(self):
        cards = [{'ref': ref} for ref in ('sold', 'music', 'football')]
        def options(**params):
            return catalogue(self.factory.get(self.url, params), 'trending', SECTIONS['trending'], cards)
        result = options()
        self.assertEqual([row['ref'] for row in cards], ['sold', 'music', 'football'])
        self.assertEqual([row['price'] for row in cards], ['', 'GBP 35.00', 'GBP 90.00'])
        self.assertEqual(result['unpriced_count'], 1)
        page = result['page_obj']
        self.assertEqual(len(page), 12)
        self.assertEqual([row['ref'] for row in page[:3]], ['football', 'music', 'rugby'])
        self.assertTrue(page[1]['selected'])
        self.assertTrue(all(row['disabled'] for row in page[3:]))
        self.assertEqual(options(price='priced')['page_obj'].paginator.count, 3)
        self.assertEqual(options(price='missing', q='sold')['page_obj'][0]['ref'], 'sold')
        self.assertEqual(len(options(page=3)['page_obj']), 6)

    def test_picks_tabs_filter_selection_catalogue_and_mutations(self):
        Event.objects.filter(pk='rugby').update(category_name='Rugby', parent_category_name='Sports')
        section = self.manual_section('picks', ['football', 'music', 'rugby', 'sold'])
        cards = [{'ref': ref} for ref in ('football', 'music', 'rugby', 'sold')]
        request = self.factory.get(self.url, {'section': 'picks', 'picks_tab': 'music', 'price': 'priced'})
        result = catalogue(request, 'picks', SECTIONS['picks'], cards, 'music')
        self.assertEqual([item['ref'] for item in result['selection_cards']], ['music'])
        self.assertEqual([(tab['key'], tab['count']) for tab in result['pick_tabs']],
                         [('football', 2), ('music', 1), ('sport', 1)])
        self.assertEqual([item['ref'] for item in result['page_obj']], ['music'])
        self.assertContains(self.post(section='picks', picks_tab='music', action='remove', reference='rugby'),
                            'Card no longer exists')
        response = self.post(section='picks', picks_tab='football', action='up', reference='sold')
        self.assertEqual(response['Location'], f'{self.url}?section=picks&picks_tab=football')
        self.assertEqual(list(section.items.values_list('title', flat=True)),
                         ['sold', 'music', 'rugby', 'football'])

    def test_section_links_and_anchors_for_all_homepage_sections(self):
        for key, (title, kind, _, _) in SECTIONS.items():
            if kind == 'links':
                continue
            with self.subTest(key=key):
                response = self.post(section=key, action='settings', heading=title, mode='automatic',
                                     visible='on', url_slug='jump-' + key, cta_href='events?category=' + key)
                self.assertEqual(response.status_code, 302)
        sections = build('en/home')['sections']
        for key, section in sections.items():
            if section['kind'] != 'links':
                self.assertEqual(section['url_slug'], 'jump-' + key)
                self.assertIn('category=' + key, section['cta_href'])
                self.assertEqual(section['mode'], 'automatic')

    def test_anchor_validation_and_clearing(self):
        fields = dict(action='settings', heading='My links', mode='manual', visible='on')
        self.assertEqual(self.post(**fields, url_slug='My-links').status_code, 302)
        response = self.post(**fields, section='clubs', url_slug='my-links')
        self.assertContains(response, 'Another homepage section already uses this slug.')
        self.assertContains(self.post(**fields, url_slug='main-content'), 'slug is reserved')
        self.assertEqual(ensure_section('trending').extra['url_slug'], 'my-links')
        self.assertEqual(self.post(**fields, url_slug='').status_code, 302)
        self.assertNotIn('url_slug', build('en/home')['sections']['trending'])

    def test_guide_card_url_override_wins_over_generated_route_and_can_be_reset(self):
        path = 'clubs/cannon'
        GuideEntry.objects.create(kind='clubs', path=path, name='Cannon', source_id='team')
        self.manual_section('clubs', [path])
        fields = dict(section='clubs', action='update', reference=path, title='Cannon')
        with patch('storefront.routing.route_index', return_value={path:{'canonical':'/en/cannon-tickets'}}):
            self.assertEqual(self.post(**fields, href='football/cannon?side=home').status_code, 302)
            card = build('en/home')['sections']['clubs']['items'][0]
            self.assertEqual(card['href'], '/en/football/cannon?side=home')
            self.assertEqual(card['path'], path)
            self.assertEqual(self.post(**fields, href='').status_code, 302)
            self.assertEqual(build('en/home')['sections']['clubs']['items'][0]['href'], '/en/cannon-tickets')

    def test_event_and_text_card_urls_do_not_change_other_sections(self):
        self.manual_section('trending', ['music'])
        self.manual_section('picks', ['music'])
        self.manual_section('plan', ['text:0'])
        self.assertEqual(self.post(action='update', reference='music', title='Music',
                                   href='concert/artist-tickets/event/music').status_code, 302)
        self.assertEqual(self.post(section='plan', action='update', reference='text:0', title='Go',
                                   href='https://example.org/info').status_code, 302)
        sections = build('en/home')['sections']
        self.assertEqual(sections['trending']['items'][0]['href'], '/en/concert/artist-tickets/event/music')
        self.assertNotIn('href', sections['picks']['items'][0])
        self.assertEqual(sections['plan']['items'][0]['href'], 'https://example.org/info')

    def test_card_url_rejects_unsafe_destinations_and_bulk_overrides(self):
        for href in ('//example.org', 'javascript:alert(1)', '../outside', 'foo bar', '/bad\\path'):
            self.assertFalse(CardForm({'href':href}).is_valid())
        section = self.manual_section('trending', [])
        response = self.post(action='bulk_add', references=['football','music'], href='same-link')
        self.assertContains(response, 'Select just one card')
        self.assertFalse(section.items.exists())

    @override_settings(API_KEY_ENFORCE=False)
    def lookup(self, path, status=200):
        result = self.client.get(reverse('storefront-resolve'), {'path': path})
        self.assertEqual(result.status_code, status, path)
        return result.json()

    def test_published_card_urls_resolve_to_exact_event_and_guide_until_cleared(self):
        from storefront.guides import rebuild_guides
        rebuild_guides()
        path = 'cities/leeds'
        self.manual_section('cities', [path])
        self.manual_section('trending', ['football', 'rugby'])
        guide = dict(section='cities', action='update', reference=path, title='Leeds')
        event = dict(action='update', reference='football', title='Match')
        self.assertEqual(self.post(**guide, href='/leeds-home').status_code, 302)
        self.assertEqual(self.post(**event, href='fixtures/my-home-match?ref=home').status_code, 302)
        self.lookup('leeds-home', 404)
        rebuild_pending(wait=True)
        self.assertEqual(self.lookup('leeds-home'), {**self.lookup(path), 'alias': True})
        self.assertEqual(self.lookup('fixtures/my-home-match'), {**self.lookup('events/football'), 'alias': True})
        self.assertEqual(self.post(**guide, href='').status_code, 302)
        self.assertEqual(self.post(**event, href='updated-slug').status_code, 302)
        rebuild_pending(wait=True)
        self.lookup('leeds-home', 404)
        self.lookup('fixtures/my-home-match', 404)
        self.assertEqual(self.lookup('updated-slug')['target'], 'football')
        self.assertEqual(self.lookup(path)['target'], path)

    def test_section_slug_routes_and_conflicts(self):
        fields = dict(action='settings', heading='Our links', mode='automatic', visible='on')
        for key in ('clubs', 'concerts', 'faq'):
            self.assertEqual(self.post(**fields, section=key, url_slug='new-' + key).status_code, 302)
        self.assertEqual(self.post(**fields, section='venues', cta_href='/ar/my-stadiums').status_code, 302)
        rebuild_pending(wait=True)
        self.assertEqual(self.lookup('new-clubs')['target'], 'clubs')
        self.assertEqual(self.lookup('new-concerts')['category'], 'concerts')
        self.assertEqual(self.lookup('new-faq')['kind'], 'home')
        self.assertEqual(self.lookup('my-stadiums')['target'], 'venues')
        self.assertContains(self.post(**fields, section='clubs', url_slug='stadiums'), 'existing page')
        self.assertContains(self.post(**fields, section='clubs', url_slug='checkout'), 'existing page')
        self.assertEqual(ensure_section('clubs').extra['url_slug'], 'new-clubs')

    def test_duplicate_card_slug_cannot_open_another_event(self):
        self.manual_section('trending', ['football', 'rugby'])
        fields = dict(action='update', title='Game', href='new-game')
        self.assertEqual(self.post(**fields, reference='football').status_code, 302)
        self.assertContains(self.post(**fields, reference='rugby'), 'already assigned')
        self.assertContains(self.post(action='update', title='Rugby', reference='rugby',
                                      href='new-name/event/football'), 'original event ID')
        rebuild_pending(wait=True)
        self.assertEqual(self.lookup('new-game')['target'], 'football')

    def test_event_prices_batched_and_ignore_test_fixtures(self):
        Event.objects.bulk_create([self.event('Seller Integration DO NOT BUY', 1, 123456)])
        with self.assertNumQueries(3):
            self.assertEqual(set(event_prices()), {'football', 'music', 'rugby'})

    def test_live_sold_out_or_zero_overrides_positive_database_amount(self):
        from django.core.cache import cache
        for name, available in [('football', False), ('rugby', True)]:
            cache.set('event:inventory:v1:' + name, {
                'customer_listings_included': True, 'available': available,
                'price': 'GBP 0.00', 'minimum_price': '0.00' if available else '95'})
        self.assertEqual(list(event_prices()), ['music'])

    def test_manual_event_cards_survive_price_changes_without_reordering(self):
        refs = ['rugby', 'sold', 'football', 'music']
        section = self.manual_section('trending', refs)
        for stock in [True, False, True]:
            Event.objects.filter(pk='football').update(supplier_tickets_available=stock)
            rendered = build('en/home')['sections']['trending']
            self.assertEqual([row['ref'] for row in rendered['items']], refs)
            self.assertEqual([item.extra['ref'] for item in section.items.all()], refs)

    @patch('dashboard.storefront_homepage.event_prices', side_effect=AssertionError('Event price check'))
    def test_all_six_guide_sections_ignore_stock_and_support_add_and_replace(self, prices):
        for key in ('artists', 'categories', 'venues', 'cities', 'competitions', 'clubs'):
            with self.subTest(key=key):
                spec = SECTIONS[key]
                group = spec[2]
                paths = [group + '/' + name for name in ('alpha', 'bravo', 'charlie')]
                GuideEntry.objects.bulk_create([GuideEntry(kind=group, path=path, name=path, source_id=path)
                                                for path in paths])
                section = self.manual_section(key, [paths[1]])
                request = self.factory.get(self.url, {'section': key, 'price': 'priced'})
                result = catalogue(request, key, spec, [{'ref': paths[1]}])
                choices = list(result['page_obj'])
                self.assertEqual([item['ref'] for item in choices[:3]], paths)
                self.assertTrue(all('price' not in item for item in choices))
                self.assertFalse(choices[0]['disabled'])
                self.assertEqual(self.post(section=key, action='bulk_add', references=[paths[0]]).status_code, 302)
                self.assertEqual(self.post(section=key, action='replace', reference=paths[1],
                                           replacement=paths[2]).status_code, 302)
                self.assertEqual([i.extra['ref'] for i in section.items.all()], [paths[2], paths[0]])
                self.assertEqual([i['ref'] for i in build('en/home')['sections'][key]['items']], [paths[2], paths[0]])
        prices.assert_not_called()

    def test_rejects_unpriced_add_and_replacement_without_losing_existing_card(self):
        section = self.manual_section('trending', ['music'])
        for fields in (dict(action='replace', reference='music', replacement='sold'),
                       dict(action='bulk_add', references=['football', 'empty-1']),
                       dict(action='add', reference='no-confirmation')):
            response = self.post(**fields)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(section.items.get().title, 'music')

    def test_valid_replacement_keeps_slot(self):
        section = self.manual_section('trending', ['rugby', 'sold', 'music'])
        response = self.post(action='replace', reference='sold', replacement='football')
        self.assertEqual(response.status_code, 302)
        self.assertEqual([row.extra['ref'] for row in section.items.all()], ['rugby', 'football', 'music'])

    def test_homepage_crest_from_selected_guide(self):
        from api.models import Tournament
        Tournament.objects.create(pk='league', tournament_name='League', tournament_image='/logo.webp')
        path = 'competitions/league-tickets'
        GuideEntry.objects.create(path=path, kind='competitions', name='League', source_id='league')
        self.assertEqual(build('en/home')['competition_crests'][path], '/logo.webp')

    @patch('storefront.management.commands.storefront_worker.close_old_connections')
    def test_worker_reports_partial_failure_without_sql(self, close_connections):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from django.db import OperationalError
        from storefront.models import PageSnapshot
        with patch('storefront.invalidation.deliver_pending'), patch(
                'storefront.builders.build', side_effect=[{}, OperationalError(1267, 'private SQL')]), \
                self.assertLogs('storefront.jobs', level='ERROR') as logs:
            with self.assertRaises(CommandError) as failed:
                call_command('storefront_worker', '--rebuild', '--once')
        self.assertIn('key=en/home type=OperationalError db_code=1267', str(failed.exception))
        self.assertNotIn('private SQL', str(failed.exception) + str(logs.output))
        self.assertEqual(PageSnapshot.objects.get(pk='en/home').error, 'OperationalError')
        with patch('storefront.invalidation.deliver_pending'), patch('storefront.builders.build', return_value={}):
            call_command('storefront_worker', '--once')
        self.assertEqual(PageSnapshot.objects.get(pk='en/home').error, '')
