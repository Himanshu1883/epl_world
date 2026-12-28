"""Arabic seed for the corresponding English privacy policy passages."""
import json
from functools import lru_cache
from pathlib import Path

from bs4 import BeautifulSoup, Comment


@lru_cache(maxsize=1)
def passages():
    return json.loads(Path(__file__).with_name('content').joinpath('privacy_policy_ar.json').read_text(encoding='utf-8'))


def translate_privacy_body(html):
    soup = BeautifulSoup(html, 'html.parser')
    seen = False
    for node in soup.find_all(string=True):
        source = ' '.join(node.split())
        if not source or isinstance(node, Comment):
            continue
        translation = passages().get(source)
        if not translation:
            return ''
        seen = True
        node.replace_with(translation)
    return str(soup) if seen else ''
