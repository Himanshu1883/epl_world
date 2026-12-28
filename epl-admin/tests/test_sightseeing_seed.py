from django.core.management import call_command
from django.test import TestCase
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory

from cms.models import PageSection
from storefront.discovery import read_discovery
from storefront.models import GuideEntry, PageSnapshot


class SightseeingSeedTest(TestCase):
    def test_guide_and_editorial_protection(self):
        path = 'sports/sightseeing'
        GuideEntry.objects.get_or_create(path=path, defaults={
            'kind': 'sports', 'source_id': '1', 'name': 'Sightseeing'})
        rows = PageSection.objects.filter(page__slug='sightseeing-tickets', key='guide-en')
        call_command('seed_sightseeing')
        self.assertFalse(rows.exists())
        call_command('seed_sightseeing', apply=True)
        call_command('seed_sightseeing', apply=True)
        PageSnapshot.objects.update_or_create(key='en/layout', defaults={'built_revision': 1})
        request = Request(APIRequestFactory().get('/', {'path': path}))
        html = read_discovery(request).data['entries'][0]['guideHtml']
        self.assertEqual(html.count('<summary>'), 8)
        self.assertEqual(html.count('<table>'), 4)
        self.assertEqual(html.count('<h2>'), 10)
        rows.update(body='<p>Edited</p>')
        call_command('seed_sightseeing', apply=True)
        self.assertEqual(rows.get().body, '<p>Edited</p>')
