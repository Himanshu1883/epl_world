from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIRequestFactory
from api.models import User
from storefront.waitlist import waitlist
from storefront.models import WaitlistContent
from storefront.crawl import crawl_manifest


class WaitlistPages(TestCase):
    def test_edit_publish_and_isolate_languages(self):
        url = reverse('dashboard:waitlists')
        self.assertEqual(self.client.get(url).status_code, 302)
        data = {'path': '/EN/italy-tickets/', 'introduction': 'About Italy',
                'form-TOTAL_FORMS': '1', 'form-INITIAL_FORMS': '0',
                'form-0-question': 'When?', 'form-0-answer': 'Check back soon.'}
        def read(language):
            return waitlist(APIRequestFactory().get('/', {'path': f'/{language}/italy-tickets'})).data
        with patch('dashboard.auth.get_dashboard_user', return_value=User(role=User.ROLE_ADMIN)):
            self.assertContains(self.client.get(url), 'Save page')
            self.assertEqual(self.client.post(url, data).status_code, 302)
            page = WaitlistContent.objects.get()
            self.assertEqual(read('en'), {})
            edit = reverse('dashboard:waitlist-edit', args=[page.pk])
            self.assertContains(self.client.get(edit), 'About Italy')
            data.update({'form-INITIAL_FORMS': '1', 'published': 'on'})
            self.assertEqual(self.client.post(edit, data).status_code, 302)
            self.assertEqual(read('ar'), {})
            self.assertEqual(read('en')['faqs'][0]['answer'], 'Check back soon.')

    def test_empty_projection_is_unavailable(self):
        with patch('storefront.crawl.caches') as caches, patch('storefront.crawl.build_manifest') as build:
            caches['storefront'].get.return_value = None
            build.return_value = {'urls': {'blog': ''}}
            response = crawl_manifest(APIRequestFactory().get('/'))
            self.assertEqual(response.status_code, 503)
            caches['storefront'].set.assert_not_called()

    def test_concurrent_reader_reuses_projection(self):
        from storefront.projection_cache import read_projection
        with patch('storefront.projection_cache.sleep'), patch('storefront.crawl.caches') as caches:
            cache = caches['storefront']
            cache.add.return_value = False
            cache.get.side_effect = [None, None, {'live': ['fixture']}]
            self.assertEqual(read_projection(cache, 'revision'), {'live': ['fixture']})

    def test_route_without_catalogue_record_is_not_advertised(self):
        from storefront.crawl import build_manifest
        path = 'la-liga/racing-santander-vs-sevilla-tickets'
        row = {'kind': 'event', 'target': 'sample', 'canonical': '/en/' + path}
        with patch('storefront.crawl.route_index', return_value={path: row}):
            manifest = build_manifest()
        self.assertIn(path, manifest['unlisted'])
        self.assertNotIn(path, manifest['urls'])
        self.assertNotIn(path, manifest['live'])

    def test_upcoming_event_remains_discoverable_without_inventory(self):
        from datetime import timedelta
        from django.utils import timezone
        from api.models import Event
        from storefront.crawl import build_manifest

        path = 'comedy/max-amini-22dec-6pm-tickets'
        Event.objects.create(event_id='sample', match_date=timezone.now()+timedelta(days=7),
                             supplier_tickets_available=False)
        row = {'kind': 'event', 'target': 'sample', 'canonical': '/en/' + path}
        with patch('storefront.crawl.route_index', return_value={path: row, 'events/sample': row}):
            manifest = build_manifest()
        self.assertIn(path, manifest['urls'])
        self.assertNotIn('events/sample', manifest['urls'])
        self.assertNotIn(path, manifest['unlisted'])
        self.assertNotIn(path, manifest['live'])
