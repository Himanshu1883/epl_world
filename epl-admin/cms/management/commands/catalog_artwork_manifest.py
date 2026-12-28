"""Transfer already-uploaded artwork assignments without scraping or uploading twice."""
import json
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from api.models import Event, Tournament
from cms.models import CmsMediaAsset, SectionItem
from storefront.homepage import ensure_section
from storefront.jobs import defer_rebuilds, request_rebuild

FIELDS = ['id','file','original_name','title','seo_filename','alt_text','caption','rights','rights_owner','width','height','content_type','byte_size','library_path','variants']
HERO = 'https://listmyticket.s3.eu-west-2.amazonaws.com/backend-uploads/tixtransfer/cms/home-hero-test-69c2fcce93.webp'

class Command(BaseCommand):
    help = 'Export or apply S3 artwork assignments; never re-sync catalogue data.'
    def add_arguments(self, parser):
        action=parser.add_mutually_exclusive_group(required=True)
        action.add_argument('--export', dest='export_path')
        action.add_argument('--apply', dest='apply_path')
    def handle(self, *args, **options):
        prefix=settings.AWS_MEDIA_PUBLIC_BASE
        if not prefix or not settings.USE_S3_CMS_MEDIA:
            raise CommandError('Configure CMS S3 storage first.')
        if options['export_path']:
            payload={'version':1,'hero':HERO,
                'competitions':list(Tournament.objects.filter(bg_image__startswith=prefix).values('tournament_id','bg_image')),
                'events':list(Event.objects.filter(bg_image__startswith=prefix).values('event_id','bg_image')),
                'assets':list(CmsMediaAsset.objects.filter(library_path__startswith='catalog-artwork/').values(*FIELDS))}
            Path(options['export_path']).write_text(json.dumps(payload,default=str,indent=2))
            self.stdout.write(f'Exported {len(payload["competitions"])} competitions and {len(payload["events"])} events.')
            return
        payload=json.loads(Path(options['apply_path']).read_text())
        if payload.get('version')!=1:raise CommandError('Unsupported manifest version.')
        for row in payload['competitions']+payload['events']:
            if not row['bg_image'].startswith(prefix+'/'):raise CommandError('Image outside configured S3 prefix.')
        if not payload['hero'].startswith(prefix+'/'):raise CommandError('Hero outside configured S3 prefix.')
        with defer_rebuilds(), transaction.atomic():
            for row in payload['assets']:
                data={k:v for k,v in row.items() if k in FIELDS}
                identity=data.pop('id')
                if not str(data.get('file','')).startswith('cms/') or '..' in data['file']:raise CommandError('Invalid media key.')
                CmsMediaAsset.objects.update_or_create(pk=identity,defaults=data)
            for row in payload['competitions']:
                Tournament.objects.filter(pk=row['tournament_id']).update(bg_image=row['bg_image'])
            for row in payload['events']:
                Event.objects.filter(pk=row['event_id']).update(bg_image=row['bg_image'])
            from cms.media_assets import replace_cms_references_to_url
            legacy_path = Path(__file__).resolve().parents[2] / 'content' / 'legacy_image_map.json'
            for old, new in json.loads(legacy_path.read_text()).items():
                replace_cms_references_to_url(old, new)
            section=ensure_section('hero')
            section.extra={**section.extra,'mode':'manual'}
            section.save(update_fields=['extra'])
            item=section.items.order_by('sort_order','pk').first()
            if item:
                item.image_url=payload['hero'];item.save(update_fields=['image_url'])
            else:
                SectionItem.objects.create(section=section,title='Find your next',body='live event.',image_url=payload['hero'],sort_order=0)
            request_rebuild()
        self.stdout.write('Applied artwork. Run storefront_worker --once --rebuild to publish.')
