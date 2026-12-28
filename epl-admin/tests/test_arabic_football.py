from io import StringIO
import json

from django.core.management import call_command
from django.test import TestCase

from cms.bilingual import EXTRA_TRANSLATION, path_key
from cms.i18n import CMS_PAGE_SECTION, fetch_translation_map, localize_section
from cms.models import LocaleString, PageSection, SitePage
from storefront.arabic_home import arabic_home_copy


class FootballArabicTest(TestCase):
    def test_football_seed_and_editorial_overrides(self):
        page = SitePage.objects.create(slug='italy', title='Serie A',
            page_type=SitePage.TYPE_ENTITY_DETAIL, extra={'entity_kind': 'tournament',
            'tournament_source_import': {'slug': 'serie-a-tickets'}})
        section = PageSection.objects.create(page=page, key='reference-article',
            extra={'body_html': '<p>English copy</p>'})
        key = dict(object_type=CMS_PAGE_SECTION, object_id=str(section.pk), locale='ar',
                   field_name=EXTRA_TRANSLATION)
        call_command('seed_arabic_football', stdout=StringIO())
        self.assertFalse(LocaleString.objects.filter(**key).exists())
        call_command('seed_arabic_football', apply=True, stdout=StringIO())
        translations = fetch_translation_map(CMS_PAGE_SECTION, [str(section.pk)], 'ar')
        translated = localize_section({'id': section.pk, 'extra': section.extra}, 'ar',
                                      cms_translations=translations)
        self.assertIn('الدوري الإيطالي', translated['extra']['body_html'])
        self.assertEqual(section.extra['body_html'], '<p>English copy</p>')
        self.assertEqual(arabic_home_copy()['aspmyra stadion'], 'ملعب أسبميرا')
        custom = json.dumps({path_key(('body_html',)): '<p>نص مخصص</p>'})
        LocaleString.objects.filter(**key).update(value=custom)
        call_command('seed_arabic_football', apply=True, stdout=StringIO())
        self.assertEqual(LocaleString.objects.get(**key).value, custom)
