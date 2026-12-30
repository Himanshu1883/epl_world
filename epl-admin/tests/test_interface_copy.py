from unittest.mock import patch
from django.test import SimpleTestCase
from cms.interface_copy import KIND, identity, inventory, overrides
from dashboard.cms.interface_copy import interface_editor
from django.test import RequestFactory


class InterfaceCopyTests(SimpleTestCase):
    def test_labels_have_two_defaults_and_stable_storage_keys(self):
        for group, pairs in inventory().items():
            for pair in pairs:
                self.assertEqual(set(pair), {'ar','en'},group)
                for lang, text in pair.items():
                    self.assertTrue(text.strip())
                    self.assertLessEqual(len(identity(lang,text)),64)

    @patch('cms.interface_copy.LocaleString.objects.filter')
    def test_only_registered_overrides_are_public(self, query):
        query.return_value.values_list.return_value = [
            ('ticket-options',identity('ar','أي عدد'),'جميع الأعداد'),
            ('ticket-options',identity('en','Any quantity'),'All quantities'),
            ('unknown',identity('en','Any quantity'),'Hidden'),
            ('ticket-options',identity('en','Removed label'),'Hidden'),
        ]
        self.assertEqual(overrides(),{'ticket-options':{'أي عدد':'جميع الأعداد','Any quantity':'All quantities'}})
        query.assert_called_once_with(object_type=KIND)

    @patch('dashboard.cms.interface_copy.render')
    @patch('dashboard.cms.interface_copy._base_context',side_effect=lambda req,**kwargs:kwargs)
    @patch('dashboard.cms.interface_copy.overrides',return_value={})
    def test_missing_count_blocks_save(self, saved, context, render):
        request=RequestFactory().post('/admin/interface-copy/?group=ticket-options',{
            'ticket-options_'+identity('en','{count} tickets'):'tickets'})
        interface_editor.__wrapped__(request)
        self.assertIn('placeholders',render.call_args.args[2]['errors'][0])
