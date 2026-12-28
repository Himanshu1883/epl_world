import csv
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from storefront.city_guides import (
    VISIT_DETAIL_FIELDS, _original_defaults, build_city_guide, city_notes, city_pages, editorial, refresh_city_copy,
)
from storefront.models import GuideEntry
from storefront.venue_guides import CONTENT


class CityGuideSeedTests(TestCase):
    def test_all_cities_replace_old_answers_and_preserve_edits(self):
        for locale in ('en', 'ar'):
            seen = set()
            for slug in city_notes():
                city = GuideEntry(path='cities/' + slug, name=slug.title())
                defaults = editorial(city, locale)
                old = _original_defaults(city, locale, defaults['stop'])
                old['neighbourhoods'] = defaults['neighbourhoods'] + ' ' + defaults['stay']
                old['arrival'] = defaults['arrival'] + ' ' + defaults['travel']
                saved = refresh_city_copy(city, locale, old, defaults)
                self.assertEqual(saved, defaults)
                for field in ('arrival', 'travel', 'stay', 'neighbourhoods'):
                    self.assertTrue(saved[field])
                    self.assertNotIn(saved[field], seen)
                    seen.add(saved[field])
                for qa in saved['faq']:
                    for text in qa.values():
                        self.assertTrue(text)
                        self.assertNotIn(text, seen)
                        seen.add(text)
                old['faq'][1]['answer'] = 'Manual edit'
                old['travel'] = 'Custom directions'
                edited = refresh_city_copy(city, locale, old, defaults)
                self.assertEqual(edited['faq'][-1]['answer'], 'Manual edit')
                self.assertEqual(edited['travel'], 'Custom directions')
                self.assertEqual(refresh_city_copy(city, locale, edited, defaults), edited)

    def test_each_catalogued_city_has_distinct_bilingual_visit_details(self):
        with (CONTENT / 'city_visit_notes.tsv').open(encoding='utf-8') as source:
            cities = {row['slug'] for row in csv.DictReader(source, delimiter='\t')}
        with (CONTENT / 'city_visit_details.tsv').open(encoding='utf-8') as source:
            details = list(csv.DictReader(source, delimiter='\t'))
        self.assertCountEqual([row['slug'] for row in details], cities)
        for locale in ('en', 'ar'):
            for field in VISIT_DETAIL_FIELDS:
                paragraphs = [row[f'{field}_{locale}'].strip() for row in details]
                self.assertTrue(all(paragraphs))
                self.assertEqual(len(set(paragraphs)), len(cities))

    def test_adds_missing_details_to_seeded_guides_only_once(self):
        city = GuideEntry.objects.create(path='cities/london', kind='cities', name='London', source_id='London')
        with patch('cms.management.commands.seed_city_guides.publish_saved_changes', return_value=True) as publish:
            call_command('seed_city_guides', apply=True, stdout=StringIO())
            page = city_pages(city).get()
            for section in page.sections.all():
                section.extra = {'guide': {'walk': '', 'stay': 'Edited'}, 'editor_key': 7}
                section.body = 'Existing introduction'
                section.save()
            publish.reset_mock()
            call_command('seed_city_guides', stdout=StringIO())
            self.assertNotIn('meal', page.sections.first().extra['guide'])
            call_command('seed_city_guides', apply=True, stdout=StringIO())
            call_command('seed_city_guides', apply=True, stdout=StringIO())
            publish.assert_called_once()
            for locale in ('en', 'ar'):
                section = page.sections.get(key='city-guide-' + locale)
                guide = build_city_guide(city, locale)
                self.assertEqual(guide['walk'], '')
                self.assertEqual(guide['stay'], 'Edited')
                self.assertEqual(guide['overview'], 'Existing introduction')
                self.assertEqual(section.extra['editor_key'], 7)
                for field in ('meal', 'neighbourhoods', 'arrival'):
                    self.assertEqual(section.extra['guide'][field], editorial(city, locale)[field])
                    self.assertEqual(guide[field], section.extra['guide'][field])

    def test_reseed_keeps_editor_changes_and_hidden_translations(self):
        city = GuideEntry.objects.create(path='cities/london', kind='cities', name='London', source_id='London')
        self.assertIn('South Bank', build_city_guide(city, 'en')['stop'])
        with patch('cms.management.commands.seed_city_guides.publish_saved_changes', return_value=True):
            call_command('seed_city_guides', stdout=StringIO())
            self.assertFalse(city_pages(city).exists())
            call_command('seed_city_guides', apply=True, stdout=StringIO())
            page = city_pages(city).get()
            self.assertEqual(page.sections.count(), 2)
            page.sections.filter(key='city-guide-en').update(body='Local editor’s introduction')
            page.sections.filter(key='city-guide-ar').update(is_visible=False)
            call_command('seed_city_guides', apply=True, stdout=StringIO())
            self.assertEqual(page.sections.count(), 2)
            self.assertEqual(build_city_guide(city, 'en')['overview'], 'Local editor’s introduction')
            self.assertIsNone(build_city_guide(city, 'ar'))
            page.is_published = False
            page.save(update_fields=['is_published'])
            self.assertIsNone(build_city_guide(city, 'en'))

    def test_new_city_without_notes_or_pictures(self):
        city = GuideEntry.objects.create(path='cities/example', kind='cities', name='Example', source_id='Example')
        for locale in ('en', 'ar'):
            data = build_city_guide(city, locale)
            self.assertIn('Example', data['overview'])
            self.assertTrue(data['faq'])
            self.assertEqual(data['venues'], [])
            self.assertEqual(data['gallery'], [])
