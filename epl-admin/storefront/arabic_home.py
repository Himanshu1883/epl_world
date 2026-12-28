"""Read once per layout build. Keep translation data separate from English CMS copy."""
from pathlib import Path
from unicodedata import combining, normalize

from django.core.management.base import CommandError
from cms.models import LocaleString

SCOPE = dict(object_type='storefront.home', field_name='text', locale='ar')


def seed_identity(key):
    """Match accent variants without changing the spelling stored by editors."""
    return ''.join(c for c in normalize('NFD', key.casefold()) if not combining(c))


def arabic_home_copy():
    copy = dict(LocaleString.objects.filter(**SCOPE).values_list('object_id', 'value'))
    for key, value in list(copy.items()):
        copy.setdefault(seed_identity(key), value)
    if 'super lig' in copy:
        copy.setdefault('süper lig', copy['super lig'])
    return copy


def translations(warn=None):
    source = Path(__file__).resolve().parents[1] / 'cms/locale_data/ar/tixtransfer-home.txt'
    return parse_translations(source.read_text(encoding='utf-8').splitlines(), warn)


def parse_translations(lines, warn=None):
    values = {}
    first_line = {}
    for n, line in enumerate(lines, 1):
        key, _, value = line.partition('|')
        key = ' '.join(key.split()).casefold()
        if not key or len(key) > 255 or not value.strip():
            raise CommandError(f'Invalid translation on line {n}')
        identity = seed_identity(key)
        if identity in first_line:
            original, number = first_line[identity]
            if warn:
                kind = 'Conflicting' if values[original] != value.strip() else 'Duplicate'
                warn(f'{kind} translation for {key!r} on line {n}. Keeping line {number}.')
            continue
        first_line[identity] = (key, n)
        values[key] = value.strip()
    return values
