"""Public URL policy shared by navigation, discovery and the crawl manifest."""
import re
from collections import Counter
from .seo_inventory import PLACEHOLDERS, FIXTURE_NAMES
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from cms.slugs import storefront_slugify
from .public_slugs import without_years

PLACEHOLDER = re.compile(r'^(?:w\d+|\d+[a-z]|team-?\d+|winner-of-.+)$')
MONTHS = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()


def stem(value):
    name = storefront_slugify(value.replace('&', ' and ').replace('_', ' '))
    return re.sub(r'(-tickets)+$', '', without_years(name))


def showtime(event):
    date = event.match_date
    if not date:
        return ''
    try:
        date = date.astimezone(ZoneInfo(getattr(event,'timezone_name','') or getattr(event,'timezone','') or 'UTC'))
    except (ZoneInfoNotFoundError, ValueError):
        if getattr(event, 'timezone', '') and event.timezone != getattr(event,'timezone_name',''):
            try:
                date = date.astimezone(ZoneInfo(event.timezone))
            except (ZoneInfoNotFoundError, ValueError):
                pass
    minute = f'{date.minute:02}' if date.minute else ''
    return f"{date.day}{MONTHS[date.month-1]}-{date.hour%12 or 12}{minute}{'pm' if date.hour>=12 else 'am'}"


def listed(name):
    return any('/'+lang+'/'+name+'-tickets'+suffix in PLACEHOLDERS
               for lang in ('en','ar') for suffix in ('','/home','/away'))


def publish(rows, events, music, upcoming, categories, artists):
    # Build destinations once per identity, then rewrite every historical alias.
    destinations = {}
    blocked = {path for path in rows if path.startswith('clubs/') and PLACEHOLDER.fullmatch(stem(path[6:])) and not listed(stem(path[6:]))}
    for path in [p for p,r in rows.items() if r['target'] in blocked]:
        del rows[path]
    occupied = {p for p,r in rows.items() if r['kind'] != 'event'}
    for path, row in list(rows.items()):
        if row['kind'] != 'guide' or row['target'] != path:
            continue
        kind = path.split('/')[0]
        old = row['canonical'][4:]
        name = stem(old.split('/')[-1])
        if kind == 'venues':
            new = 'stadiums/' + name + '-tickets'
        elif kind == 'cities':
            new = 'city/' + name.removesuffix('-event') + '-event-tickets'
        else:
            if kind == 'clubs':
                name = name.removesuffix('-team')
            new = name + '-tickets'
        if new in rows and rows[new]['target'] != path:
            new = old
        destinations[path] = new
        occupied.add(new)
        rows[new] = row.copy()
        if kind == 'clubs':
            rows.setdefault(name+'-team-tickets', row.copy())
        elif kind == 'venues':
            rows.setdefault(new[:-8],row.copy())
            rows.setdefault(new+'-tickets',row.copy())
            rows.setdefault('venues/'+new,row.copy())
    candidates = {}
    excluded = set()
    for event in events:
        key = str(event.pk)
        row = rows['events/'+key]
        old = row['canonical'][4:]
        title = stem(event.match_name or '')
        if any(PLACEHOLDER.fullmatch(x) for x in title.split('-vs-')) and '/en/'+old not in PLACEHOLDERS and '/ar/'+old not in PLACEHOLDERS:
            excluded.add(key)
            continue
        if old.startswith('concert/') and not re.search(r'-[0-9]{2}-[0-9]{2}(?:-\d+)?-tickets$',old) and (
                old == 'concert/'+str(artists.get(event.performer_a_id)) or not getattr(event,'category_name','')):
            candidates[key] = old.removesuffix('-tickets')
            continue
        match = '-vs-' in title and event.pk not in music
        category = categories.get(getattr(event,'category_id',None))
        group = 'concert' if event.pk in music else stem((category.slug or category.name) if category else event.category_name)
        parent = old.partition('/')[0] if match and '/' in old else group
        if not parent or not title:
            candidates[key] = old.removesuffix('-tickets')
            continue
        parent = stem(parent)
        if match:
            title = title.removeprefix(parent+'-')
        elif showtime(event) and re.search(r'-\d{1,4}(?:am|pm)$', title):
            title = re.sub(r'-\d{1,4}(?:am|pm)$', '', title)
            venue = stem(getattr(event,'stadium_name','') or '')
            if venue:
                title = title.removesuffix('-at-'+venue) or title
            title += '-'+showtime(event)
        candidate = parent+'/'+title
        preferred = candidate.replace('brighton-and-hove-albion', 'brighton-hove-albion')
        candidates[key] = preferred if match and preferred in FIXTURE_NAMES else candidate
    # Older links combined the artist name with a public ID. Require both to match.
    for path,row in list(rows.items()):
        if not path.startswith('event-public/') or row['target'] not in candidates:
            continue
        leaf = candidates[row['target']].split('/')[-1]
        short = re.sub(r'-\d{1,2}[a-z]{3}-\d{1,4}(am|pm)$', '', leaf)
        if short != leaf:
            rows.setdefault(short+'-tickets-'+path.split('/')[-1],row.copy())
    counts = Counter(candidates.values())
    for event in events:
        key = str(event.pk)
        if key in excluded:
            continue
        base = candidates[key]
        if (not base.startswith('concert/') or base+'-tickets' in occupied) and (counts[base]>1 or base+'-tickets' in occupied) and '-vs-' not in base and showtime(event) and not base.endswith(showtime(event)):
            base = re.sub(r'-\d{1,4}(am|pm)$','',base)+'-'+showtime(event)
        new = base+'-tickets'
        if new in occupied:
            # Repeated fixtures share the next occurrence. Preserve distinct dates.
            new = base+'-'+showtime(event)+'-tickets' if not base.endswith(showtime(event)) else new
            if new in occupied or not showtime(event):
                venue = stem(getattr(event,'stadium_name','') or getattr(event,'city_name','') or '')
                if venue and base+'-'+venue+'-tickets' not in occupied:
                    new = base+'-'+venue+'-tickets'
                else:
                    # Do not manufacture a public numeric suffix for an identical session.
                    from itertools import count
                    for ordinal in count(2):
                        new = f'{base}-session-{ordinal}-tickets'
                        if new not in occupied:
                            break
        occupied.add(new)
        destinations[key] = new
        rows[new] = dict(rows['events/'+key])
    for path,row in list(rows.items()):
        key = row['target']
        if row['kind']=='event' and key in excluded:
            del rows[path]
            continue
        if key not in destinations or row['kind'] not in ('guide','event'):
            continue
        new = destinations[key]
        row['canonical'] = '/en/'+new
        if row['kind']=='event':
            row['ticket_slug'] = new
        elif key.startswith('clubs/') and path == new:
            for side in ('home','away'):
                rows[new+'/'+side] = dict(row, canonical='/en/'+new+'/'+side)
    # The end of ticket sales does not change the public event identity.
    # Keep explicit routes and let upcoming events win ambiguous flat aliases.
    for event in events:
        key = str(event.pk)
        if key not in excluded:
            new = destinations[key]
            rows.setdefault(new.replace('/', '-'), rows[new].copy())
    return rows


def identities(routes):
    from .models import GuideEntry
    guides = dict(GuideEntry.objects.filter(kind__in=['clubs','artists','competitions','venues']).values_list('path','source_id'))
    result = {}
    for path,row in routes.items():
        if row.get('alias') or row['canonical'] != '/en/'+path:
            continue
        if row['kind']=='event':
            result['event:'+row['target']] = path
        elif row['target'] in guides and not path.endswith(('/home','/away')):
            kind = row['target'].split('/')[0]
            result[kind+':'+guides[row['target']]] = path
    return result


def remember_routes(routes):
    from .models import PublishedPath
    known = set(PublishedPath.objects.values_list('path',flat=True))
    PublishedPath.objects.bulk_create([
        PublishedPath(path=path, identity=identity)
        for identity,path in identities(routes).items() if path not in known and len(path)<=255
    ], batch_size=250, ignore_conflicts=True)
