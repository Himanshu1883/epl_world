import time
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from api.services.catalog_jobs import worker_once, fail_queued_run


class Command(BaseCommand):
    help = 'Process manual and due scheduled catalog syncs. Use --once for cron, or run continuously under Supervisor/systemd.'

    def add_arguments(self, parser):
        parser.add_argument('--run-id', type=int, help='Process one requested manual sync and exit.')
        parser.add_argument('--once', action='store_true')

    def handle(self, *args, **options):
        run_id = options.get('run_id')
        if run_id is not None:
            from api.models import CatalogSyncRun
            try:
                for delay in (1, 2, 4, 8, 15, 30):
                    close_old_connections()
                    if not CatalogSyncRun.objects.filter(pk=run_id, status='queued', trigger='manual').exclude(scope='reset').exists():
                        return
                    if worker_once(run_id=run_id):
                        return
                    time.sleep(delay)
                fail_queued_run(run_id, 'Catalog busy for a minute. Retry when the current sync finishes.')
            except Exception:
                fail_queued_run(run_id, 'Worker could not start the sync. Check the backend logs and retry.')
                raise
            return
        idle_seconds = 5
        while True:
            close_old_connections()
            worked = worker_once()
            if options['once']:
                return
            idle_seconds = 5 if worked else min(30, idle_seconds + 5)
            time.sleep(idle_seconds)
