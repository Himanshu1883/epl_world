from django.test import TestCase
from storefront.models import GuideEntry, PublishedPath
from storefront.search_routes import publish, remember_routes, stem
from storefront.routing import build_route_index
from storefront.crawl import build_manifest
from unittest.mock import patch


class SearchRoutes(TestCase):
    def test_names(self):
        self.assertEqual(stem('Athletics Track & Field Summer Games 2028'), 'athletics-track-and-field-summer-games')
        self.assertEqual(stem('Eyüpspor-tickets-tickets'), 'eyupspor')

    def test_variants(self):
        rows = {path:dict(target=path, kind='guide', canonical='/en/'+url) for path,url in
                [('venues/etihad','stadiums/etihad'),('clubs/chelsea','chelsea-team-tickets'),('clubs/w99999','w99999-tickets')]}
        publish(rows, [],set(),set(),{}, {})
        self.assertNotIn('clubs/w99999',rows)
        for name in ['stadiums/etihad','stadiums/etihad-tickets','stadiums/etihad-tickets-tickets','venues/stadiums/etihad-tickets']:
            self.assertEqual(rows[name]['canonical'],'/en/stadiums/etihad-tickets')
        for side in ['home','away']:
            self.assertEqual(rows['chelsea-tickets/'+side]['target'],'clubs/chelsea')
            self.assertEqual(rows['chelsea-tickets/'+side]['canonical'],'/en/chelsea-tickets/'+side)

    def test_history(self):
        guide = GuideEntry.objects.create(path='clubs/old',kind='clubs',name='Old',source_id='club')
        routes = build_route_index()
        remember_routes(routes)
        remember_routes(routes)
        self.assertEqual(PublishedPath.objects.count(),1)
        old = routes[guide.path]['canonical'][4:]
        guide.delete()
        GuideEntry.objects.create(path='clubs/new',kind='clubs',name='New',source_id='club')
        routes = build_route_index()
        with patch('storefront.crawl.route_index',return_value=routes):
            manifest=build_manifest()
        self.assertEqual(manifest['aliases'][old+'/home'],'new-tickets/home')
        self.assertIn('new-tickets/away',manifest['urls'])

    def test_placeholder_resolution(self):
        from dashboard.cms.redirect_views import RedirectForm
        from storefront.seo_inventory import corrections
        GuideEntry.objects.create(path='clubs/new',kind='clubs',name='New',source_id='club')
        fields = dict(source_url='/en/w39-tickets/home',status_code=301,status=True)
        with patch('storefront.routing.route_index',return_value=build_route_index()):
            form = RedirectForm(dict(fields,target_url='/en/new-tickets/home'))
            self.assertTrue(form.is_valid(),form.errors)
            form.save()
            self.assertEqual(corrections()[fields['source_url']],'/en/new-tickets/home')
        self.assertFalse(RedirectForm(dict(fields,target_url='/ar/new-tickets')).is_valid())

    def test_live_fixture_does_not_reactivate_retired_team_codes(self):
        from storefront.seo_inventory import exceptions
        paths = {'d1-tickets', '1b-tickets/away'}
        routes = {path: {'canonical': '/en/' + path} for path in paths}
        self.assertFalse(exceptions(routes, paths))

    def test_sold_venue_exceptions(self):
        from storefront.seo_inventory import exceptions
        src='stadiums/a-le-coq-arena-tickets'
        routes={src:{'canonical':'/en/'+src}}
        self.assertFalse(exceptions(routes,set()))
        self.assertEqual(exceptions(routes,{src})['/en/'+src],'/en/'+src)

    def test_past_match_keeps_nested_page_and_flat_alias(self):
        from types import SimpleNamespace
        match = SimpleNamespace(pk='match', match_name='Racing Santander vs Sevilla',
                                category_id=None, category_name='Football', match_date=None)
        path = 'la-liga/racing-santander-vs-sevilla-tickets'
        rows = {
            'events/match': dict(kind='event', target='match', canonical='/en/' + path),
            'la-liga-tickets': dict(kind='guide', target='competitions/la-liga', canonical='/en/la-liga-tickets'),
        }
        publish(rows, [match], set(), set(), {}, {})
        for alias in (path, path.replace('/', '-'), 'events/match'):
            self.assertEqual(rows[alias]['canonical'], '/en/' + path)
            self.assertEqual(rows[alias]['target'], 'match')

    def test_live_and_expired_show_routes(self):
        from types import SimpleNamespace
        from datetime import datetime, timezone
        shows = [SimpleNamespace(pk=str(i),match_name='Comedy Night',category_id=None,
                 category_name='Comedy',performer_a_id=None,team_id_a=None,
                 match_date=datetime(2027,12,23,18+i,tzinfo=timezone.utc)) for i in range(3)]
        rows={'sports/comedy':dict(kind='guide',target='sports/comedy',canonical='/en/comedy-tickets')}
        for e in shows:
            rows['events/'+e.pk]=dict(kind='event',target=e.pk,canonical='/en/old-'+e.pk)
        publish(rows,shows,set(),{'0','1'},{},{})
        self.assertEqual(rows['events/1']['canonical'],'/en/comedy/comedy-night-23dec-7pm-tickets')
        self.assertEqual(rows['events/2']['canonical'],'/en/comedy/comedy-night-23dec-8pm-tickets')
        self.assertEqual(rows['comedy-comedy-night-23dec-8pm-tickets']['target'], '2')

    def test_legacy_show_id_matches_title_and_local_showtime(self):
        from types import SimpleNamespace
        from datetime import datetime, timezone
        event = SimpleNamespace(pk='show', match_name='Max Amini at Dubai Opera 10PM',
            stadium_name='Dubai Opera', timezone='Asia/Dubai', category_id=None, category_name='Comedy',
            performer_a_id=None, team_id_a=None, match_date=datetime(2026,12,23,18,tzinfo=timezone.utc))
        rows={path:dict(kind='event',target='show',canonical='/en/max-amini-tickets-54')
              for path in ('events/show','event-public/54')}
        publish(rows,[event],set(),{'show'},{},{})
        self.assertEqual(rows['max-amini-tickets-54']['canonical'],'/en/comedy/max-amini-23dec-10pm-tickets')
        self.assertNotIn('different-show-tickets-54',rows)

    def test_removed_session_kept_only_while_on_sale(self):
        from storefront.crawl import removed_sessions
        path='cycling-track-summer-games/cycling-track-ctr03-summer-games-tickets'
        routes={path:dict(kind='event',canonical='/en/'+path)}
        self.assertEqual(removed_sessions(routes,set()),[path])
        self.assertEqual(removed_sessions(routes,{path}),[])

    def test_crawl_without_redis(self):
        from rest_framework.test import APIRequestFactory
        from storefront.crawl import crawl_manifest
        with patch('storefront.crawl.caches') as caches, patch('storefront.crawl.build_manifest') as build:
            cache = caches['storefront']
            cache.get.side_effect = OSError()
            cache.set.side_effect = OSError()
            build.return_value = {'urls': {'stadiums/wembley-tickets': ''}}
            response = crawl_manifest(APIRequestFactory().get('/api/public/crawl/'))
            self.assertEqual(response.data, build.return_value)
            build.assert_called_once()


class ComedyRoutes(TestCase):
    def test_comedy_performer_and_dated_bookings(self):
        from datetime import timedelta
        from django.utils import timezone
        from api.models import Category, Event, Performer
        from storefront.guides import rebuild_guides
        from storefront.discovery import filtered_events

        comedy = Category.objects.create(name='Comedy', slug='comedy')
        person = Performer.objects.create(performer_id='max', name='Max Amini',
                                          storefront_href='/max-amini-tickets', schema_type='person')
        person.categories.add(comedy)
        date = (timezone.now() + timedelta(days=365)).replace(day=22, month=12, hour=18, minute=0)
        for hour in (18, 22):
            Event.objects.create(event_id=str(hour), performer_a=person, category=comedy,
                                 category_name='Comedy', stadium_name='Dubai Opera',
                                 match_date=date.replace(hour=hour), timezone_name='UTC',
                                 match_name=f'Max Amini at Dubai Opera {hour-12}PM')
        rebuild_guides()
        guide = GuideEntry.objects.get(path='artists/max-amini')
        self.assertEqual(set(filtered_events(guide).values_list('pk', flat=True)), {'18','22'})
        routes = build_route_index()
        for slug in ('max-amini-tickets', 'comedy/max-amini-tickets'):
            self.assertEqual(routes[slug]['canonical'], '/en/max-amini-tickets')
            self.assertEqual(routes[slug]['target'], guide.path)
        for hour in (18, 22):
            slug = f'comedy/max-amini-22dec-{hour-12}pm-tickets'
            self.assertEqual(routes[slug]['target'], str(hour))
            self.assertEqual(routes[slug]['canonical'], '/en/'+slug)
        with patch('storefront.crawl.route_index', return_value=routes):
            manifest = build_manifest()
        self.assertNotIn('max-amini-tickets', manifest['aliases'])
        self.assertEqual(manifest['aliases']['comedy/max-amini-tickets'], 'max-amini-tickets')

        # A subsequent supplier sync can leave only the show's category.
        remember_routes(routes)
        person.categories.clear()
        person.categories.add(Category.objects.create(name='Entertainment', slug='entertainment'))
        rebuild_guides()
        refreshed = build_route_index()
        self.assertEqual(refreshed['max-amini-tickets']['target'], guide.path)
        self.assertEqual(refreshed['comedy/max-amini-tickets']['canonical'], '/en/max-amini-tickets')
        self.assertEqual(refreshed['comedy/max-amini-22dec-6pm-tickets']['target'], '18')
        with patch('storefront.crawl.route_index', return_value=refreshed):
            self.assertNotIn('max-amini-tickets', build_manifest()['aliases'])


class BreadcrumbRouteReads(TestCase):
    def test_automatic_trail_reads_routes_only_once(self):
        from rest_framework.test import APIRequestFactory
        from storefront.breadcrumbs import page_breadcrumbs
        request = APIRequestFactory().get('/', {'path': '/en/max-amini-tickets'})
        with patch('storefront.breadcrumbs.route_index', return_value={}) as lookup:
            self.assertEqual(page_breadcrumbs(request).status_code, 200)
            lookup.assert_called_once_with()
