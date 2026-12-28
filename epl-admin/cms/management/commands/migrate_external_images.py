"""Mirror existing supplier images to CMS storage and rewrite all shared references."""
from concurrent.futures import ThreadPoolExecutor
from django.db import close_old_connections
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit
from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db.models import CharField, TextField
from cms.media_assets import import_site_image_file, asset_public_url, replace_cms_references_to_url
from cms.public_cache import batch_public_cache_invalidation
from storefront.jobs import defer_rebuilds, request_rebuild

class Command(BaseCommand):
    help = 'Mirror supplier images to S3; resumable and does not sync catalogue data.'
    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='List sources without writing media or catalogue rows.')
        parser.add_argument('--url', action='append', help='Process only this supplier asset URL. Repeat for multiple files.')

    def handle(self, *args, **options):
        if not options['dry_run'] and not settings.USE_S3_CMS_MEDIA:
            raise CommandError('S3 CMS storage must be enabled.')
        map_path=Path(__file__).resolve().parents[2] / 'content' / 'supplier_image_map.json'
        mapping=json.loads(map_path.read_text()) if map_path.exists() else {}
        fields=[(m,f) for m in apps.get_models() if m._meta.app_label in ('api','cms') for f in m._meta.fields if isinstance(f,(CharField,TextField)) and any(x in f.name for x in ('image','logo','banner','photo'))]
        hosts = {'media.seatsbrokers.com', 'media.1boxoffice.com'}
        def approved_source(value):
            parts = urlsplit(value)
            return parts.scheme == 'https' and parts.netloc in hosts and parts.path.startswith('/backend-uploads/')

        urls = set(options['url'] or ())
        if urls and not all(approved_source(url) for url in urls):
            raise CommandError('Use HTTPS asset URLs on the approved supplier hosts.')
        if not urls:
            for model, field in fields:
                urls.update(value for value in model.objects.exclude(**{field.name: ''})
                            .values_list(field.name, flat=True) if value and approved_source(value))
        if options['dry_run']:
            for url in sorted(urls):
                self.stdout.write(url)
            self.stdout.write(f'{len(urls)} distinct supplier assets. Preview only.')
            return
        report={'migrated':{},'failed':[]}
        self.stdout.write(f'Found {len(urls)} distinct supplier images.', ending='\n'); self.stdout.flush()
        def upload(url):
            if url in mapping:
                return mapping[url], None
            close_old_connections()
            try:
                library='supplier-mirror/'+hashlib.sha256(url.encode()).hexdigest()
                from cms.models import CmsMediaAsset
                asset=CmsMediaAsset.objects.filter(library_path=library).first()
                if not asset:
                    with tempfile.TemporaryDirectory() as folder:
                        path=Path(folder)/(Path(urlsplit(url).path).name or 'image.webp')
                        subprocess.run(['curl','--fail','--silent','--show-error','--max-time','25','--max-filesize','12000000','--output',str(path),url.replace('https://media.1boxoffice.com/', 'https://media.seatsbrokers.com/')],check=True,capture_output=True)
                        from cms.image_validation import validate_image
                        with path.open('rb') as source:
                            validate_image(source, name=path.name, allow_svg=True)
                        asset,_=import_site_image_file(path,library,alt_text=path.stem.replace('-',' '))
                    asset.caption='Migrated from existing supplier catalogue image.'
                    asset.save(update_fields=['caption'])
                return asset_public_url(asset), None
            except Exception as exc:
                return None, type(exc).__name__
            finally:
                close_old_connections()
        with ThreadPoolExecutor(max_workers=6) as pool, defer_rebuilds(), batch_public_cache_invalidation():
            for index,(url,result) in enumerate(zip(sorted(urls),pool.map(upload, sorted(urls))),1):
                try:
                    new,error=result
                    if error: raise RuntimeError(error)
                    replace_cms_references_to_url(url,new,allow_empty=True)
                    # Includes image fields outside the shared rich-text helper.
                    for model,field in fields:model.objects.filter(**{field.name:url}).update(**{field.name:new})
                    report['migrated'][url]=new
                    # Existing shipped mappings require no write access to source files.
                    if url not in mapping or mapping[url] != new:
                        mapping[url]=new
                        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=map_path.parent, delete=False) as pending:
                            json.dump(mapping, pending, indent=2, sort_keys=True)
                        Path(pending.name).replace(map_path)
                    self.stdout.write(f'{index}/{len(urls)} migrated {Path(urlsplit(url).path).name}')
                except Exception as exc:
                    report['failed'].append({'url':url,'error':type(exc).__name__})
                    self.stdout.write(f'{index}/{len(urls)} failed {Path(urlsplit(url).path).name}: {type(exc).__name__}')
                self.stdout.flush()
                Path('/tmp/tixtransfer-supplier-images.json').write_text(json.dumps(report,indent=2))
            request_rebuild()
        self.stdout.write(f'Migrated {len(report["migrated"])}; failed {len(report["failed"])}.')
