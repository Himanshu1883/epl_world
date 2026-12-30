from unittest.mock import patch

from django.test import SimpleTestCase

from api.services.event_inventory import recent_ticket
from checkout.services import _recent_selection


class RecentCheckoutTests(SimpleTestCase):
    def setUp(self):
        self.key = 'event:inventory:v1:match'
        self.row = {'ticket_id': 'ticket', 'quantity': 2}
        self.values = {self.key + ':supplier-rows': [self.row]}
        mock = patch('api.services.event_inventory.cache.get', side_effect=self.values.get)
        mock.start()
        self.addCleanup(mock.stop)

    def test_display_rows_alone_never_qualify(self):
        self.assertIsNone(recent_ticket('match', 'ticket'))

    def test_latest_empty_result_wins(self):
        self.values[self.key + ':estimate-current'] = True
        self.values[self.key] = {'tickets': [], 'customer_listings_included': True}
        self.assertIsNone(recent_ticket('match', 'ticket'))

    @patch('api.services.event_inventory._without_own_copies')
    def test_recent_rechecks_visibility(self, visible):
        self.values[self.key + ':estimate-current'] = True
        visible.return_value = []
        self.assertIsNone(recent_ticket('match', 'ticket'))
        visible.return_value = [self.row]
        self.assertEqual(recent_ticket('match', 'ticket'), self.row)

    @patch('checkout.services._catalog_event_snapshot')
    def test_complete_selection_only(self, event):
        event.return_value = {'event_id': 'match'}
        self.values[self.key] = {'tickets': [self.row], 'customer_listings_included': True}
        self.assertIsNone(_recent_selection('match', 'other', 1))
        self.assertIsNone(_recent_selection('match', 'ticket', 3))
        self.assertEqual(_recent_selection('match', 'ticket', 2), (event.return_value, self.row))

    @patch('api.services.event_inventory._wait_for_running_check')
    @patch('api.services.event_inventory.get_event_inventory')
    def test_checkout_joins_existing_refresh(self, read, wait):
        from api.services.event_inventory import InventoryRefreshing, checkout_inventory
        read.side_effect = InventoryRefreshing('running')
        wait.return_value = {'tickets': [self.row]}
        self.assertEqual(checkout_inventory('match'), wait.return_value)
        read.assert_called_once_with('match')
        wait.assert_called_once()
