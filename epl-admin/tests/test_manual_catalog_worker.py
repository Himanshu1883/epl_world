from unittest.mock import patch
from django.test import SimpleTestCase, override_settings
from api.models import CatalogSyncRun
from api.services import catalog_jobs as jobs
from api.management.commands.catalog_sync_worker import Command


@override_settings(CATALOG_SYNC_AUTOSTART=False)
class ManualWorkerTests(SimpleTestCase):
    @patch('subprocess.Popen')
    @patch.object(jobs.transaction, 'on_commit')
    def test_manual_retry_waits_for_commit_and_targets_existing_job(self, commit, spawn):
        run = CatalogSyncRun(pk=45)
        jobs.wake_manual_run(run)
        spawn.assert_not_called()
        commit.call_args.args[0]()
        self.assertEqual(spawn.call_args.args[0][-3:], ['catalog_sync_worker', '--run-id', '45'])
        for run in (CatalogSyncRun(status='running'), CatalogSyncRun(scope='reset'),
                    CatalogSyncRun(trigger='scheduled')):
            jobs.wake_manual_run(run)
        commit.assert_called_once()

    @patch('api.management.commands.catalog_sync_worker.time.sleep')
    @patch('api.management.commands.catalog_sync_worker.worker_once', side_effect=[False, True])
    @patch.object(CatalogSyncRun.objects, 'filter')
    def test_busy_lock_retries(self, rows, worker, sleep):
        Command().handle(run_id=45)
        self.assertEqual(worker.call_count, 2)
        sleep.assert_called_once_with(1)

    @override_settings(CATALOG_SYNC_IMPORT_EVENT_COPY=False)
    def test_publish_after_import_and_report_pending_delivery(self):
        from api.models import ApiConnection, CatalogResetBackup
        run = CatalogSyncRun(pk=45, scope='events', connection=ApiConnection(pk=1))
        for published, expected in [(True, 'Storefront published'), (False, 'publication pending')]:
            with (
                self.subTest(published=published),
                patch.object(CatalogSyncRun.objects, 'filter') as rows,
                patch.object(ApiConnection.objects, 'get', return_value=run.connection),
                patch.object(CatalogResetBackup.objects, 'filter'),
                patch('cms.public_cache.batch_public_cache_invalidation'),
                patch('api.services.catalog_reset.preserve_editorial_fields'),
                patch('api.services.seatsbrokers.SeatsBrokersClient'),
                patch('api.services.sync.sync_events') as sync,
                patch('storefront.jobs.publish_saved_changes', return_value=published) as publish,
            ):
                rows.return_value.exists.return_value = False
                jobs.execute(run)
                sync.assert_called_once()
                publish.assert_called_once_with()
                completed = [c.kwargs['progress'] for c in rows.return_value.update.call_args_list
                             if c.kwargs.get('status') == 'completed']
                self.assertEqual(len(completed), 1)
                self.assertIn(expected, completed[0])
