"""Venue reference material indexed by supplier ID."""
import json
from functools import lru_cache
from pathlib import Path
from math import isfinite

CONTENT = Path(__file__).resolve().parent / "content"


@lru_cache(maxsize=8)
def read_pack(path, revision):
    return json.loads(path.read_text(encoding='utf8')) if revision else {}


def gallery_packs():
    for key in ('references', 'details', 'articles'):
        path = CONTENT / f'venue_{key}.json'
        yield read_pack(path, path.stat().st_mtime_ns if path.exists() else 0)


def reference_coordinates(venue_id):
    reference, details, article = [pack.get(str(venue_id), {}) for pack in gallery_packs()]
    candidates = [reference.get('coordinates'), article.get('coordinates'), *(details.get('coordinates') or [])]
    pairs = [pair for pair in candidates if isinstance(pair, list) and len(pair) == 2
             and all(isinstance(v, (int, float)) and isfinite(v) for v in pair)
             and abs(pair[0]) <= 90 and abs(pair[1]) <= 180]
    if pairs and all(max(abs(a - b) for a, b in zip(pair, pairs[0])) < 0.01 for pair in pairs):
        return pairs[0]
    return None
