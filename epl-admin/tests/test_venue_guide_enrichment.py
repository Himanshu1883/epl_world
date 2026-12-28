from copy import deepcopy
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from api.models import Venue
from cms.models import SitePage
from storefront import _legacy_venue_copy as legacy
from storefront.venue_copy import SEED_SOURCE, refresh_venue_copy, venue_copy, visit_notes
from storefront.venue_guides import build_venue_guide


def previous_guide(venue, slug, locale):
    plan = {'svg_url': '/map.svg', 'categories': []}
    rows = [('Capacity', '5000')]
    summary, groups = legacy.venue_copy(venue, slug, rows, plan, locale)
    data = {'name': venue.name, 'summary': summary, 'sections': groups,
            'map': plan, 'gallery': [{'url': '/photo.jpg'}], 'facts': rows}
    return legacy.add_visit_planner(legacy.enrich_venue_guide(data, locale), venue, slug, locale)


class VenueGuideEnrichmentTests(TestCase):
    def test_preserves_editor_content_and_does_not_duplicate_on_rerun(self):
        venue = Venue(name='Example Arena')
        for locale in ('en', 'ar'):
            original = previous_guide(venue, 'example-arena', locale)
            original['summary'] = 'Edited overview'
            original['sections']['seating'][0]['blocks'][0]['text'] = 'Edited seating'
            local_note = {'type': 'paragraph', 'text': 'Local transport detail'}
            original['sections']['travel'][0]['blocks'].append(local_note)
            original['sections']['faq'][-1]['blocks'][1]['text'] = 'Edited answer'
            original['sections']['facilities'] = []
            before = deepcopy(original)
            result = refresh_venue_copy(original, venue, 'example-arena', locale, 'venue-guides-v2')
            self.assertEqual(original, before)
            for key in ('summary', 'map', 'gallery', 'facts'):
                self.assertEqual(result[key], original[key])
            self.assertEqual(result['sections']['seating'], original['sections']['seating'][:1])
            self.assertEqual(result['sections']['travel'][0]['blocks'], [local_note])
            self.assertIn('Edited answer', str(result['sections']['faq']))
            self.assertEqual(result['sections']['facilities'], [])
            self.assertEqual(refresh_venue_copy(result, venue, 'example-arena', locale, SEED_SOURCE), result)
            self.assertNotIn('A lower seat can', str(result))
            self.assertNotIn('قد يقرّبك', str(result))

    def test_map_examples_are_local_and_do_not_treat_drawing_keys_as_blocks(self):
        for locale in ('en', 'ar'):
            for code in ('W12', 'E300'):
                venue = Venue(name='Arena', blocks=[
                    {'category_name': 'Field', 'full_block_name': 'field_999'},
                    {'category_name': 'West', 'full_block_name': 'west_noval-1'},
                    {'category_name': 'West', 'full_block_name': 'west_' + code},
                ])
                _, groups = venue_copy(venue, 'arena', [], {}, locale)
                self.assertIn(code, str(groups['seating']))
                self.assertNotIn('999', str(groups))
                self.assertNotIn('noval', str(groups))
                self.assertNotIn('hospitality', groups)
                self.assertNotIn('facilities', groups)
            _, groups = venue_copy(Venue(name='Unknown'), 'unknown', [], {}, locale)
            self.assertNotIn('seating', groups)

    def test_known_venues_include_local_context(self):
        for locale in ('en', 'ar'):
            texts = set()
            for slug in ('old-trafford', 'allianz-arena', 'adelaide-oval', 'anfield', 'allianz-riviera'):
                venue = Venue(name=slug.replace('-', ' ').title())
                summary, groups = venue_copy(venue, slug, [('Capacity', '5000')], {}, locale)
                self.assertTrue(summary)
                for key in ('seating', 'history', 'travel', 'faq'):
                    self.assertTrue(groups[key])
                texts.add(groups['seating'][0]['blocks'][0]['text'])
            self.assertEqual(len(texts), 5)

    def test_bilingual_plan_notes_are_distinct_including_aliases(self):
        old = visit_notes()
        new = visit_notes('venue_plan_notes.tsv')
        for i in (0, 1):
            seen = {}
            for slug in old.keys() | new.keys():
                for key, pair in {**old.get(slug, {}), **new.get(slug, {})}.items():
                    text = pair[i].strip().casefold()
                    self.assertTrue(text)
                    self.assertNotIn(text, seen, (slug, key, seen.get(text)))
                    seen[text] = slug

    @patch('cms.management.commands.seed_venue_guides.publish_saved_changes', return_value=True)
    def test_read_preview_and_publish_agree_for_previous_cms_versions(self, publish):
        venue = Venue.objects.create(venue_id='venue1', name='Old Trafford')
        page = SitePage.objects.create(slug='old-trafford-guide', title='Old Trafford',
            page_type=SitePage.TYPE_ENTITY_DETAIL, extra={'entity_kind': 'venue',
            'catalog_id': venue.pk, 'venue_view': 'detail'})
        for version, locale in enumerate(('en', 'ar'), 1):
            old = previous_guide(venue, 'old-trafford', locale)
            page.sections.create(key='venue-guide-' + locale, body=old.pop('summary'),
                extra={'guide': old, 'seed_source': f'venue-guides-v{version}', 'editor': True})
        before = [build_venue_guide(venue, lang) for lang in ('en', 'ar')]
        for guide in before:
            self.assertIn('N24', str(guide['sections']['seating']))
            self.assertEqual(len(guide['sections']['seating']), 1)
        call_command('seed_venue_guides', enrich_existing=True, stdout=StringIO())
        self.assertFalse(any(s.extra['seed_source'] == SEED_SOURCE for s in page.sections.all()))
        for _ in range(2):
            call_command('seed_venue_guides', apply=True, enrich_existing=True, stdout=StringIO())
        publish.assert_called_once()
        self.assertEqual(before, [build_venue_guide(venue, lang) for lang in ('en', 'ar')])
        for section in page.sections.all():
            self.assertTrue(section.extra['editor'])
            self.assertEqual(section.extra['seed_source'], SEED_SOURCE)


class VenueBannerTests(TestCase):
    @patch('dashboard.cms.image_upload.save_cms_media', return_value='https://example.org/banner.webp')
    def test_upload_and_clear_banner_keep_card_and_map(self, upload):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        from io import BytesIO
        from dashboard.forms import VenueForm

        venue = Venue.objects.create(venue_id='banner-test', name='Test venue',
                                     image='https://example.org/map.svg', bg_image='https://example.org/card.webp')
        data = dict(name=venue.name, image=venue.image, bg_image=venue.bg_image, banner_image='')
        photo = BytesIO()
        Image.new('RGB', (1200, 400)).save(photo, 'JPEG')
        form = VenueForm(data, {'banner_image_upload': SimpleUploadedFile('banner.jpg', photo.getvalue(), 'image/jpeg')}, instance=venue)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        venue.refresh_from_db()
        self.assertEqual(venue.banner_image, upload.return_value)
        form = VenueForm(data, instance=venue)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        venue.refresh_from_db()
        self.assertEqual((venue.banner_image, venue.image, venue.bg_image), ('', data['image'], data['bg_image']))
