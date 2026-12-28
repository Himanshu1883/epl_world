"""SEO workbook exceptions and manually resolved fixtures."""
import json
import re
from pathlib import Path
from cms.models import UrlRedirect

DATA = json.loads(Path(__file__).with_suffix('.json').read_text())
PLACEHOLDERS = frozenset(DATA['placeholders'])
FIXTURE_NAMES = frozenset(DATA['fixtureNames'])
GONE = frozenset(DATA['gone'])
PUBLIC = re.compile(r'^/(en|ar)/[a-z0-9-]+(?:/[a-z0-9-]+)*$')


def corrections():
    rows = UrlRedirect.objects.filter(status=True,status_code=301).values_list('source_url','target_url')
    return {src:dest for src,dest in rows if src in PLACEHOLDERS and PUBLIC.fullmatch(dest)
            and dest not in PLACEHOLDERS and dest not in GONE and src[:4]==dest[:4]}


def sale_paths(routes, sale, guide_ids):
    paths = set()
    for event in sale:
        row = routes.get('events/'+str(event))
        if row and row['kind']=='event':
            paths.add(row['canonical'][4:])
    for kind, source_id, path in guide_ids:
        if path in routes:
            paths.add(routes[path]['canonical'][4:])
    return paths


def exceptions(routes, live):
    result = {}
    for url in GONE:
        # A draw placeholder can inherit live fixtures. Only an editorial
        # correction should turn a retired team code into a public link.
        if re.fullmatch(r'/(?:en|ar)/(?:[a-z]\d+|\d+[a-z])-tickets(?:/home|/away)?', url):
            continue
        path = url[4:]
        row = routes.get(path)
        if row and row['canonical'][4:] in live:
            result[url] = url[:3]+row['canonical'][3:]
    return result
