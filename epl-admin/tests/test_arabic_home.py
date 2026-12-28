from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from storefront.arabic_home import SCOPE, arabic_home_copy
from cms.models import LocaleString


class ArabicHomeTest(TestCase):
    def test_seed(self):
        before = arabic_home_copy()
        call_command('seed_arabic_home')
        self.assertEqual(before, arabic_home_copy())
        call_command('seed_arabic_home', apply=True, overwrite=True)
        copy = arabic_home_copy()
        self.assertEqual(copy['top competitions'], 'أبرز البطولات')
        self.assertEqual(copy['old trafford'], 'أولد ترافورد')
        call_command('seed_arabic_home', apply=True)
        self.assertEqual(copy, arabic_home_copy())
        LocaleString.objects.filter(**SCOPE, object_id='top competitions').update(value='بطولات مختارة')
        call_command('seed_arabic_home', apply=True)
        self.assertEqual(arabic_home_copy()['top competitions'], 'بطولات مختارة')

    def test_apply_republishes_even_if_rows_are_unchanged(self):
        from unittest.mock import patch
        from storefront.management.commands.seed_arabic_home import Command

        call_command('seed_arabic_home', apply=True)
        with patch.object(Command, 'publish') as publish:
            with self.captureOnCommitCallbacks(execute=True):
                call_command('seed_arabic_home', apply=True)
                publish.assert_not_called()
            publish.assert_called_once()
        self.assertTrue(arabic_home_copy()['find your next'])
        self.assertTrue(arabic_home_copy()['live event.'])


class ArabicHomeSourceTest(SimpleTestCase):
    def test_bundled_file_has_unique_keys(self):
        from storefront.management.commands.seed_arabic_home import translations

        values = translations(warn=self.fail)
        self.assertEqual(values['diego armando maradona'], 'ملعب دييغو أرماندو مارادونا')

    def test_duplicates_keep_first_and_continue(self):
        from storefront.management.commands.seed_arabic_home import parse_translations

        warnings = []
        values = parse_translations([
            'Top artists|أبرز الفنانين',
            ' top ARTISTS |أبرز الفنانين',
            'Top   artists|الفنانون',
            'Search|بحث',
        ], warnings.append)
        self.assertEqual(values, {'top artists': 'أبرز الفنانين', 'search': 'بحث'})
        self.assertEqual(len(warnings), 2)
        self.assertIn('Duplicate', warnings[0])
        self.assertIn('Conflicting', warnings[1])
        self.assertIn('line 3. Keeping line 1', warnings[1])

    def test_invalid_rows_still_fail(self):
        from django.core.management.base import CommandError
        from storefront.management.commands.seed_arabic_home import parse_translations

        with self.assertRaisesRegex(CommandError, 'line 2'):
            parse_translations(['Search|بحث', 'Search| '])


class ArabicCollationTest(TestCase):
    def test_accented_source_duplicates(self):
        from storefront.arabic_home import parse_translations
        values = parse_translations(['Super Lig|الأول', 'Süper Lig|الثاني'])
        self.assertEqual(values, {'super lig': 'الأول'})

    def test_existing_accented_editor_value_survives_both_seeds(self):
        LocaleString.objects.create(**SCOPE, object_id='süper lig', value='ترجمة مخصصة')
        for command in ('seed_arabic_football', 'seed_arabic_home'):
            call_command(command, apply=True)
            copy = arabic_home_copy()
            self.assertEqual(copy['super lig'], 'ترجمة مخصصة')
            self.assertEqual(copy['süper lig'], 'ترجمة مخصصة')
            self.assertFalse(LocaleString.objects.filter(**SCOPE, object_id='super lig').exclude(object_id='süper lig').exists())

    def test_mysql_duplicate_retry(self):
        from unittest.mock import patch
        from django.db import IntegrityError
        error = IntegrityError(1062, "Duplicate entry for key 'cms_locale_strings.uniq_cms_locale_string'")
        with patch('storefront.management.commands.seed_arabic_home.translations', return_value={'super lig': 'الدوري التركي الممتاز'}), patch.object(LocaleString.objects, 'bulk_create', side_effect=error):
            call_command('seed_arabic_home', apply=True)
        self.assertEqual(arabic_home_copy()['süper lig'], 'الدوري التركي الممتاز')
