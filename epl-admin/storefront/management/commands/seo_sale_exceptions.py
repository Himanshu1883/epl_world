import csv

from django.core.management.base import BaseCommand
from storefront.crawl import build_manifest


class Command(BaseCommand):
    help = 'Report tab 4 URLs kept available due to current ticket inventory.'

    def handle(self, **options):
        report = build_manifest()
        writer = csv.writer(self.stdout,lineterminator='\n')
        writer.writerow(['Removed URL','Live destination','Status','Reason'])
        for src, target in sorted(report['exceptions'].items()):
            writer.writerow([src,target,200 if src==target else 301,'On sale in catalogue'])
