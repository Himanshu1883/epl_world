import logging
import time
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections
from storefront.jobs import request_rebuild, rebuild_pending
from storefront.invalidation import deliver_pending


class Command(BaseCommand):
    help = 'Build bounded storefront snapshots; run continuously under a process supervisor.'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true')
        parser.add_argument('--rebuild', action='store_true')

    def handle(self, *args, **options):
        if options['rebuild']:
            request_rebuild()
        last_refresh = time.monotonic()
        failures = 0
        while True:
            try:
                close_old_connections()
                # Only the homepage needs clock-driven event eligibility refreshes.
                # Layout/catalog edits still enqueue both snapshots through signals.
                # The rebuild clears 'snapshot:home' itself when the homepage changed; leave the
                # storefront's discovery cache (routes, breadcrumbs, listings) alone.
                if time.monotonic() - last_refresh >= 60:
                    request_rebuild(keys=('en/home',), clear_discovery=False)
                    last_refresh = time.monotonic()
                deliver_pending()
                errors = []
                count = rebuild_pending(wait=options['once'], failures=errors)
                deliver_pending()
                failures = 0
            except Exception as exc:
                if options['once']:
                    raise
                failures += 1
                delay = min(60, 5 * 2 ** min(failures - 1, 4))
                # Avoid logging connection strings or upstream exception bodies.
                logging.getLogger(__name__).error(
                    'Storefront worker failed: type=%s; retry in %ss', type(exc).__name__, delay)
                time.sleep(delay)
                continue
            if options['once']:
                if errors:
                    raise CommandError(f'Built {count} storefront snapshots. Failed: ' + ', '.join(errors))
                self.stdout.write(f'Built {count} storefront snapshots.')
                return
            time.sleep(2)
