"""Isolated importer checks: run `.venv/bin/python tests/test_tournament_import.py`.

Uses only an in-memory SQLite database. Never connects to the configured database.
"""
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
from django.conf import settings
settings.DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
settings.CACHES = {key: {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'} for key in ('default', 'storefront')}
import django
django.setup()
from django.db import connection
from django.db.models.signals import post_save, post_delete, pre_save, pre_delete, m2m_changed
from django.core.management import call_command
from cms.models import SitePage, PageSection, SectionItem, LocaleString
from cms.i18n import CMS_PAGE_SECTION, fetch_translation_map, localize_section
from cms.rich_text import sanitize_blog_html
from scripts.scrape_tournament_content import extract

# CMS publication signals are not part of this isolated import test and reference
# unrelated tables. They are disabled only in this standalone test process.
for signal in (post_save, post_delete, pre_save, pre_delete, m2m_changed):
    signal.receivers = []
with connection.schema_editor() as editor:
    for model in (SitePage, PageSection, SectionItem, LocaleString):
        editor.create_model(model)


class TournamentImportTests(unittest.TestCase):
    def test_source_extraction_and_sanitization(self):
        source = '<h1>Cup Tickets</h1><div class="fc_tickets"><h2>History</h2><p>Article ' + 'text ' * 30 + '</p><script>secret()</script><a href="javascript:alert(1)">Bad</a><a href="/en/cup-tickets">Cup</a><table><tr><td>2026</td></tr></table></div>'
        record = extract(source, 'https://tickets.eplworld.com/en/cup-tickets', 'en')
        self.assertNotIn('secret()', record['html'])
        self.assertNotIn('javascript:', record['html'])
        self.assertIn('<table>', record['html'])
        self.assertIn('/en/cup-tickets', record['html'])
        self.assertTrue(record['article_available'])

    def test_missing_article_keeps_metadata(self):
        record = extract('<title>Cup</title><h1>تذاكر البطولة</h1>', 'https://tickets.eplworld.com/ar/cup-tickets', 'ar')
        self.assertFalse(record['article_available'])
        self.assertEqual(record['html'], '')
        self.assertEqual(record['title'], 'تذاكر البطولة')

    def test_preview_idempotence_and_arabic_extra(self):
        en = {'title':'Cup Tickets','seo_title':'Cup','seo_description':'About the cup', 'text':'History', 'html':'<h2>History</h2><p>English article</p>', 'source_url':'https://tickets.eplworld.com/en/cup-tickets','sha256':'test','teams':[]}
        ar = {**en, 'title':'تذاكر البطولة','text':'تاريخ البطولة','html':'<h2>تاريخ البطولة</h2><p>النص العربي</p>'}
        seed = {'version':1,'tournaments':[{'slug':'cup-tickets','locales':{'en':en,'ar':ar}}]}
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory)/'seed.json'
            file.write_text(json.dumps(seed))
            with patch('cms.management.commands.import_tournament_content.route_index', return_value={}), patch('cms.management.commands.import_tournament_content.resolve_tournament', return_value=SimpleNamespace(pk='test-cup')):
                call_command('import_tournament_content', file=file, stdout=io.StringIO())
                self.assertEqual(SitePage.objects.count(), 0)
                call_command('import_tournament_content', file=file, apply=True, stdout=io.StringIO())
                article = PageSection.objects.get(key='reference-article')
                translations = fetch_translation_map(CMS_PAGE_SECTION,[str(article.pk)],'ar')
                localized = localize_section({'id':article.pk,'body':article.body,'extra':article.extra,'items':[]},'ar',cms_translations=translations)
                self.assertIn('النص العربي', localized['extra']['body_html'])
                self.assertNotIn('English article', localized['extra']['body_html'])
                article.body = 'Manual admin edit'
                article.save()
                call_command('import_tournament_content', file=file, apply=True, stdout=io.StringIO())
                article.refresh_from_db()
                self.assertEqual(article.body, 'Manual admin edit')
                self.assertEqual(SitePage.objects.count(), 1)


if __name__ == '__main__':
    unittest.main()
