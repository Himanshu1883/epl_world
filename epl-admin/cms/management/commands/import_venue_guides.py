"""Build the venue reference pack offline; page requests never call Wikimedia."""
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils.html import strip_tags
from django.utils.text import slugify

from api.models import Venue
from cms.storage import cms_media_storage

PACK = Path(__file__).resolve().parents[2] / 'content' / 'venue_references.json'
WIKI = 'https://en.wikipedia.org/w/api.php'
COMMONS = 'https://commons.wikimedia.org/w/api.php'
SPORTS_PLACE = re.compile(r'stadium|arena|cricket ground|ballpark|concert hall|theat[er]+|racecourse|race track|music venue|sports (venue|complex)|velodrome|amphitheat', re.I)


def query(session, endpoint, **params):
    response = session.get(endpoint, params=dict(action='query', format='json', formatversion=2, **params), timeout=20)
    response.raise_for_status()
    data = response.json()
    if 'error' in data:
        raise ValueError(data['error'].get('code'))
    return data['query']


def photo(session, storage, filename, slug):
    info = query(session, COMMONS, titles='File:' + filename, prop='imageinfo',
                 iiprop='url|extmetadata|mime', iiurlwidth=960)['pages'][0].get('imageinfo', [])
    if not info:
        return None
    info = info[0]
    meta = {k: unescape(strip_tags(v.get('value', ''))).strip() for k, v in info['extmetadata'].items()}
    license_name = meta.get('LicenseShortName', '')
    if not re.fullmatch(r'CC (?:BY(?:-SA)? [1-4]\.0|0)|CC0|Public domain', license_name, re.I):
        return None
    if info.get('mime') not in ('image/jpeg', 'image/png', 'image/webp'):
        return None
    key = f'cms/venue-guides/{slug}/{hashlib.sha256(filename.encode()).hexdigest()[:16]}.webp'
    if not storage.exists(key):
        response = session.get(info.get('thumburl') or info['url'], timeout=25)
        response.raise_for_status()
        key = storage.save(key, ContentFile(response.content, name='photo.jpg'))
    return dict(url=storage.url(key), credit=meta.get('Artist', ''), license=license_name,
                source=info['descriptionurl'], caption=filename.rsplit('.', 1)[0].replace('_', ' '))


class Command(BaseCommand):
    help = 'Research venue articles and import their attributed Commons photographs to S3.'

    def add_arguments(self, parser):
        parser.add_argument('--details', action='store_true', help='Import structured facts and additional gallery views.')
        parser.add_argument('--sections', action='store_true', help='Import sourced excerpts about history, facilities, seating and travel.')
        parser.add_argument('--resume', action='store_true', help='Only process venues missing from this reference pack.')

    def handle(self, **options):
        if not settings.USE_S3_CMS_MEDIA:
            raise CommandError('Configure CMS S3 storage before importing venue photographs.')
        storage = cms_media_storage()
        session = requests.Session()
        session.mount('https://', HTTPAdapter(max_retries=Retry(total=3, backoff_factor=1,
                      status_forcelist=(429,502,503,504), respect_retry_after_header=True)))
        session.headers['User-Agent'] = 'TixTransferVenueGuide/1.0 (https://www.tixtransfer.com/en/contact-us)'
        pack = json.loads(PACK.read_text(encoding='utf8')) if PACK.exists() else {}
        venues = list(Venue.objects.exclude(name='').values_list('pk', 'name', 'city_name'))
        venues.sort(key=lambda row: row[1] != 'Adelaide Oval')
        if options.get('resume'):
            saved = PACK.with_name('venue_articles.json' if options.get('sections') else 'venue_details.json') if options.get('sections') or options.get('details') else PACK
            completed = json.loads(saved.read_text(encoding='utf8')) if saved.exists() else {}
            venues = [row for row in venues if row[0] not in completed]
        if options.get('sections'):
            return self.sections(session, storage, venues)
        if options.get('details'):
            return self.details(session, storage, venues)
        for start in range(0, len(venues), 15):
            batch = venues[start:start + 15]
            try:
                result = query(session, WIKI, titles='|'.join(row[1] for row in batch), redirects=1,
                               prop='extracts|coordinates|pageimages|info|pageprops', exintro=1, explaintext=1,
                               exsentences=4, exlimit=20, piprop='name', pilimit=20, inprop='url')
            except (requests.RequestException, ValueError) as exc:
                self.stderr.write(f'Article batch {start}: {exc}')
                continue
            aliases = {r['from']: r['to'] for key in ('normalized','redirects') for r in result.get(key, [])}
            pages = {p['title']: p for p in result['pages']}
            for pk, name, city in batch:
                title = aliases.get(name, name)
                page = pages.get(aliases.get(title, title), {})
                intro = page.get('extract', '').strip()
                if ('disambiguation' in page.get('pageprops', {}) or not SPORTS_PLACE.search(intro[:420])
                        or (city and city.casefold() not in intro.casefold() and name != 'Adelaide Oval')):
                    continue
                row = dict(summary=intro, source=page['fullurl'], gallery=pack.get(pk, {}).get('gallery', []))
                coords = page.get('coordinates') or []
                if coords:
                    row['coordinates'] = [coords[0]['lat'], coords[0]['lon']]
                if page.get('pageimage') and not row['gallery']:
                    try:
                        image = photo(session, storage, page['pageimage'], slugify(name))
                        if image:
                            row['gallery'].append(image)
                    except (requests.RequestException, ValueError, OSError) as exc:
                        self.stderr.write(f'{name}: {exc}')
                pack[pk] = row
            temporary = PACK.with_suffix('.tmp')
            temporary.write_text(json.dumps(pack, ensure_ascii=False, indent=2), encoding='utf8')
            temporary.replace(PACK)
            self.stdout.write(f'{min(start+15,len(venues))}/{len(venues)} venues checked; {len(pack)} matched')

    def details(self, session, storage, venues):
        target = PACK.with_name('venue_details.json')
        records = json.loads(target.read_text(encoding='utf8')) if target.exists() else {}

        def gallery(item):
            pk, name, category = item
            images = list(records.get(pk, {}).get('gallery', []))
            if len(images) >= 2:
                return pk, images
            try:
                files = query(session, COMMONS, list='categorymembers', cmtitle='Category:'+category,
                              cmnamespace=6, cmlimit=50).get('categorymembers', [])
                for file in files:
                    filename = file['title'][5:]
                    if not filename.lower().endswith(('.jpg','.jpeg','.png','.webp')) or re.search(
                            r'logo|portrait|diagram|\bmap\b|plaque|ticket|coat of arms|headshot',filename,re.I):
                        continue
                    if slugify(name) not in slugify(filename) and slugify(category) not in slugify(filename):
                        continue
                    image = photo(session,storage,filename,slugify(name))
                    if image and image['url'] not in [p['url'] for p in images]:
                        images.append(image)
                    if len(images) >= 2:
                        break
            except (ValueError,OSError,requests.RequestException) as exc:
                self.stderr.write(f'Gallery {name}: {exc}')
            return pk,images

        for start in range(0,len(venues),20):
            batch = venues[start:start+20]
            result = query(session,WIKI,titles='|'.join(v[1] for v in batch),redirects=1,
                           prop='pageprops|extracts|coordinates|info',inprop='url',exintro=1,
                           explaintext=1,exsentences=6,exlimit=20)
            aliases = {r['from']:r['to'] for key in ('normalized','redirects') for r in result.get(key,[])}
            pages = {p['title']:p for p in result['pages']}
            selected = {}
            for pk,name,city in batch:
                title = aliases.get(name,name)
                page = pages.get(aliases.get(title,title),{})
                intro = page.get('extract','')
                props = page.get('pageprops',{})
                if ('wikibase_item' in props and 'disambiguation' not in props and SPORTS_PLACE.search(intro[:420])
                        and (not city or city.casefold() in intro.casefold() or name=='Adelaide Oval')):
                    selected[pk] = (name,props['wikibase_item'],page)
            if not selected:
                continue
            response = session.get('https://www.wikidata.org/w/api.php',params={'action':'wbgetentities',
                'format':'json','ids':'|'.join(set(v[1] for v in selected.values())),'props':'claims'},timeout=35)
            response.raise_for_status()
            entities = response.json()['entities']
            work = []
            for pk,(name,qid,page) in selected.items():
                claims = entities.get(qid,{}).get('claims',{})
                def statement(prop):
                    rows = sorted(claims.get(prop,[]),key=lambda r:r['rank']!='preferred')
                    return next((r['mainsnak']['datavalue']['value'] for r in rows
                                 if r['rank']!='deprecated' and 'P582' not in r.get('qualifiers',{}) and 'datavalue' in r['mainsnak']),None)
                facts = []
                opened = statement('P1619')
                capacity = statement('P1083')
                if opened and opened['precision'] >= 9:
                    facts.append(['Opened',opened['time'][1:5]])
                if capacity and capacity['amount'].lstrip('+').isdigit():
                    facts.append(['Capacity',f"{int(capacity['amount']):,}"])
                row = records.setdefault(pk,{})
                row.update(facts=facts,source='https://www.wikidata.org/wiki/'+qid,article=page['fullurl'],
                           summary=page['extract'],coordinates=[[c['lat'],c['lon']] for c in page.get('coordinates',[])][:1])
                work.append((pk,name,statement('P373') or page['title']))
            with ThreadPoolExecutor(max_workers=3) as pool:
                for pk,photos in pool.map(gallery,work):
                    records[pk]['gallery'] = photos
            temporary = target.with_suffix('.tmp')
            temporary.write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf8')
            temporary.replace(target)
            self.stdout.write(f'Details: {start+len(batch)}/{len(venues)} checked.')

    def sections(self, session, storage, venues):
        target = PACK.with_name('venue_articles.json')
        records = json.loads(target.read_text(encoding='utf8')) if target.exists() else {}
        known = json.loads(PACK.read_text(encoding='utf8')) if PACK.exists() else {}
        headings = {
            'history': r'^history|^construction|^redevelopment',
            'seating': r'^stands?$|^seating|^grandstands?$|^structure and facilities',
            'facilities': r'^facilities$|^accessibility|^amenities',
            'travel': r'^transport|^public transit|^access$',
            'hospitality': r'^hospitality|^premium seating|^suites$',
        }
        def lookup(venue):
            pk,name,city = venue
            if re.search(r'\btest|^tba$|^the venue$', name, re.I):
                return pk,None
            try:
                result = query(session,WIKI,titles=name,redirects=1,prop='extracts|info|pageprops|pageimages|coordinates',
                               explaintext=1,exsectionformat='wiki',inprop='url',piprop='name')
                page = result['pages'][0]
                text = page.get('extract','')
                chunks = re.split(r'^={2,6}\s*(.+?)\s*={2,6}\s*$',text,flags=re.M)
                intro = chunks[0].strip()
                if ('disambiguation' in page.get('pageprops',{}) or not SPORTS_PLACE.search(intro[:500])
                        or (city and city.casefold() not in text.casefold() and name!='Adelaide Oval')):
                    return pk,None
                sections = {}
                for title,body in zip(chunks[1::2],chunks[2::2]):
                    paragraph = next((p.strip() for p in body.splitlines() if len(p.strip()) > 80),'')
                    if not paragraph:
                        continue
                    for group,pattern in headings.items():
                        if group not in sections and re.search(pattern,title,re.I):
                            excerpt = re.split(r'(?<=[.!?])\s+(?=[A-Z])',paragraph)
                            sections[group] = [{'title':title,'blocks':[{'type':'paragraph','text':' '.join(excerpt[:2])}]}]
                row = {'summary':intro.split('\n')[0],'source':page['fullurl'],'sections':sections}
                if page.get('coordinates'):
                    c=page['coordinates'][0]
                    row['coordinates']=[c['lat'],c['lon']]
                if page.get('pageimage') and not known.get(pk,{}).get('gallery'):
                    image=photo(session,storage,page['pageimage'],slugify(name))
                    if image:
                        row['gallery']=[image]
                return pk,row
            except (ValueError,OSError,requests.RequestException) as exc:
                self.stderr.write(f'Article {name}: {exc}')
                return pk,None
        with ThreadPoolExecutor(max_workers=3) as pool:
            for i,(pk,row) in enumerate(pool.map(lookup,venues),1):
                if row:
                    records[pk]=row
                if i % 20 == 0 or i==len(venues):
                    temporary=target.with_suffix('.tmp')
                    temporary.write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf8')
                    temporary.replace(target)
                    self.stdout.write(f'Articles: {i}/{len(venues)} checked.')
