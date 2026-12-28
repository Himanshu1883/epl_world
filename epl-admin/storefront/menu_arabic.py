"""Translate menu display strings without modifying supplier IDs or URLs."""
from functools import lru_cache
import json
from pathlib import Path
import re

from .arabic_home import translations


@lru_cache(maxsize=1)
def menu_defaults():
    source = Path(__file__).resolve().parents[1] / 'cms/locale_data/ar/menu_sports.json'
    labels = {key.casefold(): text for key, text in json.loads(source.read_text('utf-8')).items()}
    labels.update(translations())
    return labels


DAYS = dict(zip('Monday Tuesday Wednesday Thursday Friday Saturday Sunday'.split(),
                'الاثنين الثلاثاء الأربعاء الخميس الجمعة السبت الأحد'.split()))
STAGES = {
    'group stage': 'دور المجموعات', 'round of 16': 'دور الـ16', 'roud of 16': 'دور الـ16',
    'quarter final': 'ربع النهائي', 'semi final': 'نصف النهائي', 'final': 'النهائي',
}
TENNIS = {
    "Women's and Men's Final Pack": 'باقة نهائي السيدات والرجال',
    "Men's / Women's": 'الرجال والسيدات', "Men's & Ladies'": 'الرجال والسيدات',
    "Gentlemen's Doubles": 'زوجي الرجال', "Men's": 'الرجال', "Ladies'": 'السيدات',
    "Women's": 'السيدات', 'Day Session': 'الفترة النهارية', 'Evening Session': 'الفترة المسائية',
    'Night Session': 'الفترة الليلية', 'Full Day': 'اليوم الكامل', 'Session': 'الفترة',
    'August': 'أغسطس', 'September': 'سبتمبر', 'Final Round': 'الجولة النهائية',
    'Practice Day': 'يوم التدريب', 'Round of 16': 'دور الـ16',
    'Round': 'الجولة', 'Final': 'النهائي', 'Day': 'اليوم',
}
TERMS = re.compile(r'(?<!\w)(?:' + '|'.join(map(re.escape, sorted(TENNIS, key=len, reverse=True))) + r')(?!\w)')


def sports_title(value, translate):
    """Match complete supplier formats first, before splitting ordinary fixtures on vs."""
    match = re.fullmatch(r'Day (\d+) (\w+) Ticket (.+?) vs (.+?) (\d+)(?:st|nd|rd|th) Rothesay Ashes Series', value)
    if match:
        day, weekday, first, second, test = match.groups()
        return (f'{translate(first)} ضد {translate(second)} – سلسلة آشز للكريكيت برعاية روثساي، '
                f'المباراة {test}، اليوم {day} ({DAYS.get(weekday, weekday)})')

    match = re.fullmatch(r'(.+?)(?: ([A-Z]{2,4}\d{2,4}[A-Z]?))? Summer Games (\d{4})', value)
    if match:
        sport, session, year = match.groups()
        return ' · '.join(filter(None, [translate(sport), f'الألعاب الصيفية {year}', session]))

    match = re.fullmatch(r'(.+ Grand Prix) (\d{4})', value)
    if match:
        return f'{translate(match[1])} {match[2]}'

    match = re.fullmatch(r"(Roland-Garros|Wimbledon|US Open|The Open Championship) (.+)", value)
    if match or re.match(r"Day \d+: Men", value):
        name = translate(match[1]) + ' ' if match else ''
        detail = (match[2] if match else value).replace('’', "'")
        detail = re.sub(r'Quarter[ -]?[Ff]inals?', 'ربع النهائي', detail)
        detail = re.sub(r'Semi[ -]?[Ff]inals?', 'نصف النهائي', detail)
        detail = re.sub(r'(\d+)(?:st|nd|rd|th)\b', r'\1', detail)
        detail = re.sub(r'(\d+(?:/\d+)?) Round', r'الدور \1', detail)
        return name + TERMS.sub(lambda m: TENNIS[m[0]], detail)

    match = re.fullmatch(r"(Quarter?final|Semifinal|Bronze Final|Final)(?: (\d+))? Men's Rugby World Cup (\d+)", value)
    if match:
        stage, number, year = match.groups()
        label = {'Semifinal': 'نصف النهائي', 'Bronze Final': 'مباراة المركز الثالث',
                 'Final': 'النهائي'}.get(stage, 'ربع النهائي')
        return f'كأس العالم للرغبي للرجال {year} – {label} {number or ""}'.strip()

    match = re.fullmatch(r'(.+) R16 M(\d+)', value)
    if match:
        return f'{translate(match[1])} – دور الـ16، المباراة {match[2]}'
    match = re.fullmatch(r'(1st|2nd|3rd) Pool ([A-F/]+)', value)
    if match:
        place = {'1st': 'متصدر', '2nd': 'وصيف', '3rd': 'ثالث'}[match[1]]
        return f'{place} المجموعة {match[2]}'
    match = re.fullmatch(r'(.+?)(?: -)? Pool ([A-F])', value)
    if match and ' vs ' not in value:
        return f'{translate(match[1])} – المجموعة {match[2]}'

    match = re.fullmatch(r'(?:Match (\d+) )?(Euro \d+) (.+) Tickets', value)
    if match and match[3].casefold() in STAGES:
        prefix = f'المباراة {match[1]} – ' if match[1] else ''
        return f'{prefix}{translate(match[2])} – {STAGES[match[3].casefold()]}'
    match = re.fullmatch(r'(.+?) Final(?: (\d{4}))?', value)
    if match:
        return f'نهائي {translate(match[1])} {match[2] or ""}'.strip()
    if re.fullmatch(r'[A-Za-z]+/[A-Za-z]+', value):
        parts = value.split('/')
        if all(part.casefold() in menu_defaults() for part in parts):
            return ' أو '.join(map(translate, parts))
    return ''
