"""English storefront defaults for the two order forms, independent of the live site."""
import json
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def order_pages():
    source = Path(__file__).resolve().parents[1] / 'seed_data/storefront_order_pages.json'
    return json.loads(source.read_text(encoding='utf-8'))
