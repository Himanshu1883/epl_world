from unittest.mock import patch

from django.test import SimpleTestCase

from storefront import ticket_totals as totals


class TicketTotalsTests(SimpleTestCase):
    def test_busy_refresh_keeps_unknown_and_allows_next_read(self):
        empty = {'customer_listings_included': True, 'tickets': []}
        with patch.object(totals, 'get_event_inventory', side_effect=[
            totals.InventoryRefreshing('busy'), empty
        ]) as lookup, self.assertNoLogs(totals.__name__, level='WARNING'):
            self.assertEqual(totals.refresh_quantities(['busy'], []), {'busy': None})
            self.assertEqual(totals.refresh_quantities(['busy'], []), {'busy': 0})
            self.assertEqual(lookup.call_count, 2)

    def test_unexpected_failure_still_warns(self):
        with patch.object(totals, 'get_event_inventory', side_effect=RuntimeError()), self.assertLogs(
            totals.__name__, level='WARNING'
        ):
            self.assertEqual(totals.refresh_quantities(['broken'], []), {'broken': None})
