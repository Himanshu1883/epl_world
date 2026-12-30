from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIRequestFactory

from cms.models import SitePage
from storefront.company import company_content


class OrderPageTests(TestCase):
    def get_page(self, slug):
        return company_content(APIRequestFactory().get('/'), slug=slug)

    def test_bundled_fallback_matches_scoped_import(self):
        slugs = ['track-order', 'sell-your-tickets']
        existing = list(SitePage.objects.values_list('slug', flat=True))
        before = {slug: self.get_page(slug).data['data'] for slug in slugs}
        self.assertIn('PDF Tickets', [item['label'] for item in before['track-order']['contents']])
        self.assertIn('Selling FAQ', [item['label'] for item in before['sell-your-tickets']['contents']])
        call_command('import_epl_company_pages', '--orders-only', stdout=StringIO())
        self.assertCountEqual(SitePage.objects.values_list('slug', flat=True), existing + ['epl-company-' + s for s in slugs])
        for slug in slugs:
            self.assertTrue(before[slug]['form']['fields'])
            self.assertEqual(self.get_page(slug).data['data'], before[slug])

    def test_rerun_preserves_edits_and_unpublished_pages(self):
        call_command('import_epl_company_pages', '--orders-only', stdout=StringIO())
        SitePage.objects.filter(slug='epl-company-track-order').update(is_published=False)
        SitePage.objects.filter(slug='epl-company-sell-your-tickets').update(title='Edited')
        call_command('import_epl_company_pages', '--orders-only', stdout=StringIO())
        self.assertEqual(self.get_page('track-order').status_code, 404)
        self.assertEqual(self.get_page('sell-your-tickets').data['data']['title'], 'Edited')
