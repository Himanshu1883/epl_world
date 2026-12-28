from unittest.mock import patch
from django.test import SimpleTestCase
from storefront.builders import add_home_prices


class HomepagePrices(SimpleTestCase):
    @patch('cms.event_lifecycle.apply_public_state')
    @patch('api.services.public_event_fields.inventory_with_fallback')
    @patch('api.services.public_event_fields.Event.objects.select_related')
    def test_manual_and_automatic_cards_use_one_batch(self, events, inventory, state):
        ids = ['concert', 'manual', 'sold', 'blocked', 'missing']
        cards = [{'event_id': key} for key in ids]
        events.return_value.in_bulk.return_value = dict(zip(ids, ids))
        state.side_effect = lambda event, row, locale: dict(row, can_purchase=event != 'blocked')
        inventory.return_value = {
            'event:inventory:v1:' + key: dict(available=key != 'sold', minimum_price='45', price='£45')
            for key in ids[:-1]
        }
        add_home_prices(cards)
        inventory.assert_called_once_with(dict(zip(ids, ids)))
        self.assertEqual([card.get('price_with_symbol') for card in cards],
                         ['£45', '£45', None, None, None])

    @patch('api.services.public_event_fields.cache.get_many')
    @patch('api.services.public_event_fields.listing_minima')
    def test_local_stock_and_complete_live_cache(self, minima, cached):
        from api.services.public_event_fields import inventory_with_fallback
        from decimal import Decimal
        from types import SimpleNamespace
        event = SimpleNamespace(supplier_tickets_available=False, price_start_from=0, price_with_symbol='')
        cached.return_value = {'event:inventory:v1:live': {
            'customer_listings_included': True, 'available': True, 'minimum_price': '25', 'price': '£25'}}
        minima.return_value = {'local': (Decimal('40'), 'GBP')}
        result = inventory_with_fallback({'local': event, 'live': event})
        minima.assert_called_once_with(['local'])
        self.assertEqual(result['event:inventory:v1:local']['price'], 'GBP 40.00')
        self.assertEqual(result['event:inventory:v1:live']['price'], '£25')
