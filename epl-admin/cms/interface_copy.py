"""Store only overrides. Stable source keys survive reordering and partial edits."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from .models import LocaleString

KIND = 'epl.interface'


@lru_cache(maxsize=1)
def inventory():
    return json.loads((Path(__file__).parent/'content'/'interface_copy.json').read_text())


def identity(lang, text):
    return lang + '_' + sha256(text.encode()).hexdigest()[:32]


def overrides():
    saved = LocaleString.objects.filter(object_type=KIND).values_list('object_id','field_name','value')
    result = {}
    registry = inventory()
    for group, field, value in saved:
        for pair in registry.get(group, []):
            lang = field[:2]
            if lang in pair and identity(lang, pair[lang]) == field:
                result.setdefault(group, {})[pair[lang]] = value
                break
    return result
