import json
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import caches
from django.test import TestCase, RequestFactory, override_settings
from django.urls import resolve, reverse
from django.utils import timezone

from api.models import Category, Event, Tournament, User
from cms.models import SitePage
from dashboard.storefront_menus import editor_catalog, storefront_menus, _version
from storefront.homepage import ensure_section
from storefront.menu_layout import expand_layout, localized_layout
from storefront.models import GuideEntry, PageSnapshot
from storefront.navigation import navigation
from storefront.site_content import site_content
from storefront.views import snapshot


@override_settings(CACHES={
    'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'menu-default'},
    'storefront': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'menu-layout'},
})
class MenuEditorTests(TestCase):
    def setUp(self):
        for alias in ('default', 'storefront'):
            caches[alias].clear()
        self.factory = RequestFactory()
        self.url = reverse('dashboard:storefront-menus')
        self.page = ensure_section('hero').page
        self.page.extra = {'keep': 'unrelated', 'storefront': {'noindex': True}}
        self.page.save()
        self.site = site_content()
        self.layout = expand_layout(self.site, None, edit=True)
        self.version = _version(self.page)

    def send(self, method='post', role=User.ROLE_ADMIN):
        request = getattr(self.factory, method)(self.url, {'version': self.version, 'layout': json.dumps(self.layout)} if method=='post' else {})
        request.resolver_match = resolve(self.url)
        request.session = {}
        from django.contrib.messages.storage.fallback import FallbackStorage
        request._messages = FallbackStorage(request)
        with patch('dashboard.auth.get_dashboard_user',return_value=User(role=role)):
            return storefront_menus(request)

    def test_editor_renders_and_is_admin_only(self):
        response = self.send('get')
        self.assertContains(response, 'menu-editor.js')
        self.assertContains(response, 'menu-layout')
        self.assertEqual(self.send(role=User.ROLE_SUPPORT).status_code,302)
        self.page.refresh_from_db()
        self.assertNotIn('menu_layout', self.page.extra)

    def test_catalog_follows_competition_team_and_upcoming_fixtures(self):
        now = timezone.now()
        football = Category.objects.create(name='Football', synced_at=now)
        league = Tournament.objects.create(tournament_id='league', category=football, synced_at=now)
        cup = Tournament.objects.create(tournament_id='cup', category=football, synced_at=now)
        GuideEntry.objects.bulk_create([
            GuideEntry(kind='sports', path='sports/football', name='Football', source_id=str(football.pk)),
            GuideEntry(kind='competitions', path='competitions/premier-league', name='Premier League', source_id=league.pk),
            GuideEntry(kind='competitions', path='competitions/fa-cup', name='FA Cup', source_id=cup.pk),
            GuideEntry(kind='clubs', path='clubs/arsenal', name='Arsenal', source_id='arsenal'),
        ])
        Event.objects.bulk_create([
            Event(event_id=pk, match_name='Arsenal vs Liverpool', category_name='Football',
                  tournament=competition, team_id_a='arsenal', match_date=now+timedelta(days=days), synced_at=now)
            for pk, competition, days in [('1',league,1), ('2',cup,2), ('3',league,-1)]
        ])
        catalog = editor_catalog()
        self.assertIn('competitions/premier-league', catalog['football'])
        relations = catalog['relations']
        self.assertEqual(relations['competitions']['competitions/premier-league'], ['clubs/arsenal'])
        self.assertEqual(relations['competition_events']['competitions/premier-league'], ['1'])
        self.assertEqual(relations['club_events']['clubs/arsenal'], ['1','2'])
        self.assertNotIn('3', catalog['events'])
        self.assertIn('أرسنال', catalog['events']['1']['ar'])

    def test_move_hide_add_and_localize_without_modifying_homepage(self):
        self.layout['header'].reverse()
        self.layout['header'][1]['visible']=False
        self.layout['groups']['artists']['position']=1
        self.layout['groups']['concerts']['position']=0
        self.layout['header'].append({'kind':'custom','title':'Plan','ar':'خطط','href':'/en/events',
                                      'items':[{'title':'Help','ar':'مساعدة','href':'/en/faq'}]})
        self.layout['groups']['competitions']['items'] = [
            {'ref':'competitions/serie-a'}, {'ref':'competitions/la-liga','visible':False},
            {'title':'More','ar':'المزيد','href':'/en/competitions'}]
        self.layout['footer'].reverse()
        self.layout['footer'][1].update(source='', items=[{'title':'Policies','ar':'السياسات','href':'/en/legal-privacy-policy'}])
        response = self.send()
        self.assertEqual(response.status_code,200, response.content)
        self.page.refresh_from_db()
        self.assertTrue(self.page.extra['storefront']['noindex'])
        self.assertEqual(self.page.extra['keep'], 'unrelated')
        published = {}
        published['site'] = site_content(layout=published)
        ar = localized_layout(published,'ar')['menu_layout']
        self.assertEqual(ar['header'][0]['title'],'تذاكر أخرى')
        self.assertEqual(ar['header'][-1]['items'][0]['title'],'مساعدة')
        self.assertNotIn('الرياضات',[i['title'] for i in ar['header']])
        self.assertEqual(ar['footer'][0]['kind'],'strip')
        self.assertEqual(ar['footer'][1]['items'][0]['title'],'السياسات')
        self.assertEqual(ar['groups']['concerts']['position'],0)
        self.assertEqual(ar['groups']['artists']['position'],1)
        self.assertEqual(ar['groups']['competitions']['items'][0],{'ref':'competitions/serie-a'})
        self.assertEqual(self.send().status_code,400)

    def test_nested_overrides_follow_the_selected_parent_in_both_languages(self):
        league = 'football|competitions/premier-league'
        club = league + '|clubs/arsenal'
        cup = 'football|competitions/fa-cup'
        sport = 'sports|sports/football'
        self.layout['branches'] = {
            league: [{'ref':'clubs/liverpool'}, {'ref':'clubs/arsenal'}],
            club: [{'ref':'123', 'title':'Arsenal at home', 'ar':'أرسنال على أرضه'},
                   {'title':'All dates', 'ar':'كل المواعيد', 'href':'/en/arsenal-tickets'}],
            cup: [{'ref':'clubs/arsenal', 'visible':False}],
            sport: [{'ref':'competitions/fa-cup'}],
        }
        response = self.send()
        self.assertEqual(response.status_code, 200, response.content)
        published = {}
        published['site'] = site_content(layout=published)
        for locale in ('ar', 'en'):
            result = localized_layout(published, locale)['menu_layout']
            branches = result['branches']
            self.assertEqual(branches[league], self.layout['branches'][league])
            self.assertFalse(branches[cup][0]['visible'])
            self.assertEqual(branches[sport][0]['ref'], 'competitions/fa-cup')
            self.assertEqual(branches[club][0]['title'], 'أرسنال على أرضه' if locale=='ar' else 'Arsenal at home')
            self.assertEqual(branches[club][1]['href'], '/en/arsenal-tickets')
            self.assertNotIn('ar', branches[club][0])
            self.assertEqual(result['groups']['competitions']['items'], [])
            published['site'] = site_content(layout=published)

    def test_reject_unsafe_branch_urls_and_duplicate_members(self):
        parent = 'football|competitions/premier-league'
        for rules in ([{'ref':'clubs/arsenal', 'href':'javascript:alert(1)'}],
                      [{'ref':'clubs/arsenal'}, {'ref':'clubs/arsenal'}]):
            self.layout['branches'] = {parent: rules}
            self.assertEqual(self.send().status_code,400)
            self.page.refresh_from_db()
            self.assertNotIn('menu_layout', self.page.extra)

    def test_reject_nested_unsafe_urls(self):
        self.layout['groups']['artists']['items']=[{'title':'bad','ar':'اختبار','href':'javascript:alert(1)'}]
        self.assertEqual(self.send().status_code,400)
        self.assertNotIn('menu_layout',SitePage.objects.get(pk=self.page.pk).extra)

    def test_upgrades_cached_english_snapshot_without_rebuild(self):
        data={'site':self.site,'navigation_groups':{'clubs':[{'name':'Arsenal','path':'clubs/arsenal'}]}}
        PageSnapshot.objects.update_or_create(key='en/layout', defaults={
            'built_revision':1,'digest':'test','body':json.dumps({'data':data}).encode()})
        for locale,label in [('ar','تذاكر كرة القدم'), ('en','Football tickets'), ('ar','تذاكر كرة القدم')]:
            response=snapshot(self.factory.get('/',{'locale':locale}), 'layout')
            result=json.loads(response.content)['data']
            self.assertEqual(result['menu_layout']['header'][0]['title'],label)
            self.assertEqual(result['navigation_groups']['clubs'][0]['name'],'أرسنال' if locale=='ar' else 'Arsenal')
            self.assertEqual(result['menu_layout']['header'][0]['href'],'/en/football-tickets')

    @patch('storefront.navigation.decorate')
    @patch('storefront.navigation.venue_menu_backgrounds',return_value={})
    def test_navigation_caches_by_language_and_scope(self, *_):
        GuideEntry.objects.bulk_create([GuideEntry(path='cities/amsterdam',name='Amsterdam',kind='cities',source_id='1'),
            GuideEntry(path='sports/football',name='Football',kind='sports',source_id='2')])
        for scope in ('other','all'):
            for locale in ('en','ar','en'):
                req=self.factory.get('/',{'menu':scope,'locale':locale})
                data=json.loads(navigation(req).content)['data']
                self.assertEqual(data['cities'][0]['name'],'أمستردام' if locale=='ar' else 'Amsterdam')
                self.assertEqual(bool(data['sports']),scope=='all')
