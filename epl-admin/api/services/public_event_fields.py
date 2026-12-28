"""Keep stock projections out of long-lived public response caches."""
from copy import deepcopy
from django.core.cache import cache
from api.models import Event

VOLATILE = frozenset(('price_start_from', 'price_with_symbol', 'availability',
                      'lifecycle', 'event_status', 'can_purchase'))


def event_rows(payload):
    if isinstance(payload, dict):
        if 'event_id' in payload or payload.get('type') == 'event':
            yield payload
        for value in payload.values():
            yield from event_rows(value)
    elif isinstance(payload, list):
        for value in payload:
            yield from event_rows(value)


def stable_response(response):
    if response.status_code != 200:
        return response
    response.data = deepcopy(response.data)
    for row in event_rows(response.data):
        for field in VOLATILE:
            row.pop(field, None)
    return response


def listing_minima(ids):
    """One listing read and one grouped hold read regardless of card count."""
    from django.db.models import F, Sum, Subquery
    from django.utils import timezone
    from checkout.models import Cart
    from listings.models import Listing, ListingSettings
    from listings.sales import unit_price_with_fee

    now = timezone.now()
    fee = ListingSettings.objects.filter(pk=1).values('service_fee_percent')[:1]
    rows = list(Listing.objects.filter(event_id__in=ids, status=Listing.STATUS_ACTIVE,
        quantity__gt=F('quantity_sold'), price__gt=0).exclude(event_starts_at__lte=now)
        .order_by().only('pk', 'event_id', 'quantity', 'quantity_sold', 'price', 'currency')
        .annotate(card_fee=Subquery(fee)))
    if not rows:
        return {}
    held = dict(Cart.objects.filter(source=Cart.SOURCE_LISTING, status=Cart.STATUS_ACTIVE,
        hold_expires_at__gt=now, ticket_id__in=[row.pk.hex for row in rows])
        .order_by().values('ticket_id').annotate(total=Sum('quantity')).values_list('ticket_id', 'total'))
    minima = {}
    default_fee = ListingSettings._meta.get_field('service_fee_percent').get_default()
    for row in rows:
        if row.quantity - row.quantity_sold <= held.get(row.pk.hex, 0):
            continue
        eid, currency = row.event_id, row.currency
        price = unit_price_with_fee(row, row.card_fee if row.card_fee is not None else default_fee)
        if eid not in minima or price < minima[eid][0]:
            minima[eid] = (price, currency)
    return minima


def inventory_with_fallback(events):
    """Reuse lifecycle rows for catalogue prices. Never query a supplier for cards."""
    from decimal import Decimal
    keys = {pk: f'event:inventory:v1:{pk}' for pk in events}
    inventory = cache.get_many(list(keys.values())) if keys else {}
    # A complete live result already includes customer listings.
    missing = [pk for pk, key in keys.items()
               if not (inventory.get(key) or {}).get('customer_listings_included')]
    local = listing_minima(missing) if missing else {}
    for pk in missing:
        event = events[pk]
        key = keys[pk]
        stock = inventory.get(key) or {
            'available': event.supplier_tickets_available,
            'minimum_price': event.price_start_from, 'price': event.price_with_symbol,
        }
        if pk in local:
            amount, currency = local[pk]
            current = Decimal(str(stock.get('minimum_price') or 0))
            if stock.get('available') is False or current <= 0 or amount < current:
                stock = {'available': True, 'minimum_price': amount, 'price': f'{currency} {amount:.2f}'}
        inventory[key] = stock
    return inventory


def hydrate_response(response, locale='en'):
    if response.status_code != 200:
        return response
    from cms.event_lifecycle import apply_public_state
    response.data = deepcopy(response.data)
    rows = list(event_rows(response.data))
    ids = {str(row.get('event_id', row.get('id'))) for row in rows}
    events = Event.objects.select_related('seo_lifecycle', 'venue').in_bulk(ids)
    # This cache is written by get_event_inventory with a 15s TTL, never SWR.
    inventory = inventory_with_fallback(events)
    for row in rows:
        pk = str(row.get('event_id', row.get('id')))
        event = events.get(pk)
        if row.get('type') == 'event':
            # Preserve the search contract: prices are catalog strings, read fresh.
            row['price_start_from'] = str(event.price_start_from) if event and event.price_start_from else ''
            row['price_with_symbol'] = event.price_with_symbol if event else ''
        else:
            stock = inventory.get(f'event:inventory:v1:{pk}')
            row.update(price_start_from=stock['minimum_price'] if stock else None,
                       price_with_symbol=stock['price'] if stock else '',
                       availability=('available' if stock['available'] else 'sold_out') if stock and stock['available'] is not None else 'unknown')
            if event:
                row.update(apply_public_state(event, row, locale))
            else:
                from cms.event_lifecycle import public_state
                state = public_state(Event(event_id=pk), locale)
                state.update(status='ended', can_purchase=False, imminent=False)
                row.update(can_purchase=False, event_status='ended', availability='unknown',
                           price_start_from=None, price_with_symbol='', lifecycle=state)
    return response
