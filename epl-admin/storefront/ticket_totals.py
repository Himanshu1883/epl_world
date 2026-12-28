"""Refresh quantities for requested listing scopes, inside the web process."""
from collections import deque
import logging
from concurrent.futures import Future, ThreadPoolExecutor, wait
from threading import Lock

from django.db import connections
from api.services.event_inventory import (
    BACKGROUND_BUDGET_SECONDS, InventoryRefreshing, active_tickets, get_event_inventory,
)


_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='listing-quantity')
_lock = Lock()
_pending = {}
_queue = deque()
_running = 0
COLD_READ_WAIT_SECONDS = 0.25


def _dispatch():
    """Called with the lock held. Only active requests enter the executor queue."""
    global _running
    while _running < 2 and _queue:
        event_id = _queue.popleft()
        try:
            _pool.submit(_check, event_id)
        except RuntimeError:  # Web process is shutting down.
            for pending_id in (event_id, *_queue):
                _pending.pop(pending_id).cancel()
            _queue.clear()
            return
        _running += 1


def _check(event_id):
    global _running
    quantity = None
    try:
        data = get_event_inventory(event_id, budget=BACKGROUND_BUDGET_SECONDS)
        if data.get('customer_listings_included'):
            quantity = sum(int(row['quantity']) for row in active_tickets(data['tickets']))
    except InventoryRefreshing:
        # Another worker holds the refresh lock. Leave the quantity unknown
        # so discovery retains any existing count and the next read can use the result.
        logging.getLogger(__name__).debug('Inventory refresh pending for %s', event_id)
    except Exception:
        logging.getLogger(__name__).warning('Listing quantity check failed for %s', event_id, exc_info=True)
    finally:
        connections.close_all()
        with _lock:
            _pending.pop(event_id).set_result(quantity)
            _running -= 1
            _dispatch()


def refresh_quantities(missing, stale):
    """Give cold reads a single short grace period while queued checks continue."""
    cold = {}
    with _lock:
        for ids, priority in ((missing, True), (stale, False)):
            for event_id in ids:
                if event_id not in _pending:
                    if len(_pending) >= 4096:
                        continue
                    _pending[event_id] = Future()
                    if priority:
                        _queue.appendleft(event_id)
                    else:
                        _queue.append(event_id)
                if priority:
                    cold[event_id] = _pending[event_id]
        _dispatch()
    if cold:
        wait(cold.values(), timeout=COLD_READ_WAIT_SECONDS)
    return {key: job.result() for key, job in cold.items() if job.done() and not job.cancelled()}
