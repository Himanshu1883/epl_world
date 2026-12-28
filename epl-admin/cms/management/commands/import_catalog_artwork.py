"""Import licensed catalogue photography through the existing CMS S3 pipeline."""
import hashlib
import json
import tempfile
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.db.models import Q
from django.utils.text import slugify
from PIL import Image
from api.models import Tournament, Event
from cms.models import CmsMediaAsset
from cms.media_assets import import_site_image_file, asset_public_url
from cms.tournament_web_images import search, fetch, queries_for, normalized, related_to_page
from storefront.jobs import request_rebuild


class Command(BaseCommand):
    help = 'Import attributed competition and event venue photos as compressed WebP in S3.'

    def add_arguments(self, parser):
        parser.add_argument('--report', default='/tmp/tixtransfer-artwork-report.json')
        parser.add_argument('--competitions-only', action='store_true')
        parser.add_argument('--venues-only', action='store_true')
        parser.add_argument('--name', default='')
        parser.add_argument('--query', default='')
        parser.add_argument('--force', action='store_true')

    def handle(self, *args, **options):
        if not settings.USE_S3_CMS_MEDIA:
            raise CommandError('Enable CMS S3 storage first.')
        report_path = Path(options['report'])
        report = json.loads(report_path.read_text()) if report_path.exists() else {'competitions': [], 'venues': [], 'missing': []}
        used = set()
        tournament_images = list(Tournament.objects.exclude(bg_image='').values_list('bg_image', flat=True))

        def photograph(queries, unique=False, venue=False):
            for query in queries:
                try:
                    photos = search(query)
                except Exception:
                    continue
                for photo in photos[:8]:
                    if venue:
                        title = normalized(photo['title'])
                        context = normalized(photo['title'] + ' ' + photo['description'] + ' ' + photo['subjects'])
                        if any(word in title for word in ('airways', 'boeing', 'airbus', 'passenger side', 'railway station', 'fortress', 'platz 11')):
                            continue
                        if not any(word in context for word in ('stadium', 'stadion', 'stadio', 'stade', 'arena', 'football ground', 'tennis court', 'circuit', 'velodrome')):
                            continue
                    if venue:
                        terms = [t for t in normalized(query).split() if t not in {'the','stadium','stadio','stade','arena','de','del','des','da','di','park'}]
                        if not terms or sum(t in context.split() for t in terms) < min(2, len(terms)):
                            continue
                    elif not related_to_page(photo, SimpleNamespace(slug=slugify(name), title=name)):
                        continue
                    source = photo['source_page']
                    if unique and source in used:
                        continue
                    library = 'catalog-artwork/' + hashlib.sha256(source.encode()).hexdigest()[:24]
                    asset = CmsMediaAsset.objects.filter(library_path=library).first()
                    try:
                        if not asset:
                            try:
                                raw = fetch(photo['download_url'], attempts=1)
                            except Exception:
                                raw = fetch(photo['original_url'], attempts=1)
                            with Image.open(BytesIO(raw)) as im:
                                im.load()
                                im.thumbnail((1600, 1600))
                                output = BytesIO()
                                im.convert('RGB').save(output, 'WEBP', quality=78, method=6)
                            with tempfile.TemporaryDirectory() as folder:
                                path = Path(folder) / (slugify(query)[:80] + '.webp')
                                path.write_bytes(output.getvalue())
                                asset, _ = import_site_image_file(path, library, alt_text=photo['title'][:255])
                            asset.title = photo['title'][:255]
                            asset.rights_owner = photo['artist'][:200]
                            asset.rights = json.dumps({k:photo[k] for k in ('title','artist','license','license_url','source_page')})
                            asset.caption = 'Resized and compressed to WebP; illustrative venue or sport photograph.'
                            asset.save(update_fields=['title','rights_owner','rights','caption'])
                        used.add(source)
                        return asset_public_url(asset)
                    except Exception:
                        continue
            return ''

        tournaments = list(Tournament.objects.exclude(tournament_name='').order_by('tournament_name'))
        for tournament in ([] if options['venues_only'] else tournaments):
            if options['name'] and tournament.tournament_name != options['name']:
                continue
            if not options['force'] and tournament.bg_image.startswith(settings.AWS_MEDIA_PUBLIC_BASE):
                continue
            name = tournament.tournament_name
            page = SimpleNamespace(slug=slugify(name), title=name)
            queries = queries_for(page)
            if 'Summer Games' not in name and not any(term in name for term in ('League','Ligue','Liga','Serie','Cup','Euro','Bundesliga')):
                queries = [name.replace('2027','').strip() + ' sport']
            if options['query']:
                queries = [options['query']]
            url = photograph(queries, unique=True)
            if url:
                Tournament.objects.filter(pk=tournament.pk).update(bg_image=url)
                report['competitions'].append({'id':str(tournament.pk),'name':name,'url':url})
            else:
                report['missing'].append({'type':'competition','name':name})
            self.stdout.write(f'Competition {name}: {"uploaded" if url else "no suitable source"}')
            Path(options['report']).write_text(json.dumps(report, indent=2))
        if not options['competitions_only']:
            venues = Event.objects.exclude(stadium_name='').order_by().values_list('stadium_name',flat=True).distinct()
            for venue in venues:
                events = Event.objects.filter(stadium_name=venue)
                pending = events.filter(Q(bg_image='') | Q(bg_image__isnull=True) | Q(bg_image__in=tournament_images))
                if not pending.exists():
                    continue
                if any(word in venue.lower() for word in ('test ', 'tbc', 'to be confirmed')):
                    report['missing'].append({'type':'venue','name':venue})
                    continue
                aliases = {
                    'LA Memorial Coliseum': 'Los Angeles Memorial Coliseum',
                    'Olympic Grande Torino Stadium': 'Stadio Olimpico Grande Torino',
                    'Estadio Benito Stripe': 'Stadio Benito Stirpe',
                    'Stadio Olimpico': 'Stadio Olimpico Rome',
                    'Europa-Park Stadium': 'Europa Park Stadion Freiburg',
                    'Opel Arena': 'MEWA Arena Mainz',
                    'Etihad': 'City of Manchester Stadium',
                    'Stadium of Light': 'Stadium of Light Sunderland',
                    'Stamford Bridge': 'Stamford Bridge Chelsea stadium',
                    'Sardegna Cagliari': 'Unipol Domus Cagliari',
                    'Allianz Stadium': 'Juventus Stadium Turin',
                    'The Weserstadion': 'Weserstadion Bremen',
                }
                query = aliases.get(venue, venue)
                url = photograph([query + ' stadium'], venue=True)
                if url:
                    count = pending.update(bg_image=url)
                    report['venues'].append({'name':venue,'url':url,'events':count})
                else:
                    report['missing'].append({'type':'venue','name':venue})
                self.stdout.write(f'Venue {venue}: {"uploaded" if url else "no suitable source"}')
                Path(options['report']).write_text(json.dumps(report, indent=2))
        # An illustrative competition photo covers events without a findable venue photo.
        for tournament in Tournament.objects.exclude(bg_image=''):
            Event.objects.filter(Q(tournament_id=tournament.pk) | Q(tournament_id_external=tournament.pk)).filter(Q(bg_image='') | Q(bg_image__isnull=True)).update(bg_image=tournament.bg_image)
        request_rebuild()
        self.stdout.write('Finished. Report: ' + options['report'])
