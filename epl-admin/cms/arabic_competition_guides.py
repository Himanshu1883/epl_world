"""Curated Arabic guides keyed by the public competition slug."""
from functools import lru_cache
import json
from pathlib import Path

from cms.rich_text import sanitize_blog_html


@lru_cache(maxsize=1)
def arabic_competition_guides():
    path = Path(__file__).with_name('content') / 'arabic_competition_guides.json'
    return {slug: sanitize_blog_html(html)
            for slug, html in json.loads(path.read_text(encoding='utf-8')).items()}
