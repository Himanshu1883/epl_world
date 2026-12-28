"""Keep migrated supplier URLs on our bucket when catalogue data is refreshed."""
import json
from functools import lru_cache
from pathlib import Path

_MAP_PATH = Path(__file__).resolve().parent / 'content' / 'supplier_image_map.json'


@lru_cache(maxsize=2)
def _mapping(revision):
    return json.loads(_MAP_PATH.read_text(encoding='utf-8')) if revision else {}


def hosted_supplier_image(value):
    if not value or not value.startswith(('https://media.seatsbrokers.com/', 'https://media.1boxoffice.com/')):
        return value
    try:
        revision = _MAP_PATH.stat().st_mtime_ns
    except FileNotFoundError:
        revision = 0
    return _mapping(revision).get(value, value)
