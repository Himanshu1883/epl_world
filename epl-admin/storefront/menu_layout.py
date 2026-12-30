"""Bilingual storefront chrome. Editorial rules refer to stable guide paths and event IDs."""
from copy import deepcopy
from functools import lru_cache
import json
import re

from cms.i18n import fetch_catalog_name_map, localize_display_label
from .site_content import DEFAULTS
from .menu_arabic import menu_defaults, sports_title

GROUPS = {
    'competitions': ('Competitions', 'البطولات'),
    'clubs': ('Football clubs', 'أندية كرة القدم'),
    'sports': ('Sports', 'الرياضات'),
    'artists': ('Artists', 'الفنانون'),
    'concerts': ('Upcoming concerts', 'الحفلات القادمة'),
    'cities': ('Cities', 'المدن'),
    'venues': ('Venues', 'أماكن الفعاليات'),
    'other': ('Other events', 'فعاليات أخرى'),
    'discover': ('Discover EPL World', 'عن إي بي إل وورلد'),
}
COPY = {
    'footer_heading': (DEFAULTS['footer_heading'], 'تجربتك القادمة تبدأ هنا'),
    'footer_description': (DEFAULTS['footer_description'], 'ابحث عن تذاكر المباريات حسب النادي أو البطولة أو الملعب.'),
    'cta_label': (DEFAULTS['cta_label'], 'ابحث عن تذاكر'),
    'footer_note': (DEFAULTS['footer_note'], 'قد تتغير مواعيد الفعاليات وأماكنها. تحقّق من تفاصيل الفعالية قبل ترتيب سفرك.'),
    'copyright': ('All rights reserved.', 'جميع الحقوق محفوظة.'),
}
LABELS = {
    'Matches': 'المباريات', 'Clubs': 'الأندية', 'Tournaments': 'البطولات',
    'Blog': 'المدوّنة', 'Popular venues': 'أشهر الملاعب',
    'Football tickets': 'تذاكر كرة القدم', 'Concert tickets': 'تذاكر الحفلات', 'Other tickets': 'تذاكر أخرى',
    'Explore': 'استكشف', 'Top competitions': 'أبرز البطولات', 'Popular clubs': 'الأندية الأكثر شعبية',
    'Explore by city': 'استكشف حسب المدينة', 'Support': 'الدعم', 'Legal': 'المعلومات القانونية',
    'Help centre': 'مركز المساعدة', 'Contact us': 'اتصل بنا', 'About EPL World': 'عن إي بي إل وورلد',
    'Terms and conditions': 'الشروط والأحكام', 'Privacy policy': 'سياسة الخصوصية',
    'Event calendar': 'جدول الفعاليات', 'All sports': 'جميع الرياضات',
    'Oasis Concerts 2027': 'حفلات أوايسس 2027', 'Oasis concert': 'حفلة أوايسس', 'Oasis': 'أوايسس',
    'Culture, Theatre & Arts': 'الثقافة والمسرح والفنون', 'Sightseeing': 'الجولات السياحية',
    'Comedy': 'الكوميديا', 'LA 2028': 'لوس أنجلوس 2028',
    'Athens': 'أثينا', 'Amsterdam': 'أمستردام', 'Abu Dhabi': 'أبوظبي',
    'Veltins Arena': 'فيلتينس أرينا', 'Veltins-Arena': 'فيلتينس أرينا',
    'Waldstadion an der Kaiserlinde': 'ملعب فالدشتاديون آن دير كايزرلينده',
    'Allegiant Stadium': 'ملعب أليجيانت', 'Europa-Park Stadion': 'ملعب يوروبا بارك',
    '2028 Stadium': 'ملعب 2028', '3 Arena': 'ثري أرينا', 'ABBA Arena': 'أبا أرينا',
    'Accor Stadium': 'ملعب أكور', 'Club': 'نادٍ', 'Artist': 'فنان', 'City guide': 'دليل المدينة',
    'Category': 'فئة', 'Manchester City': 'مانشستر سيتي', 'Arsenal': 'أرسنال',
    'Schalke 04': 'شالكه 04',
    'ABN AMRO Open': 'بطولة إيه بي إن أمرو المفتوحة', 'Session': 'الجلسة',
    'morning/afternoon': 'صباحية ومسائية', 'evening': 'مسائية',
    **dict(GROUPS.values()), **dict(COPY.values()),
}
FOOTERS = ('footer_explore', 'footer_competitions', 'footer_clubs', 'footer_venues', 'footer_legal', 'footer_support', 'footer_cities')
PANELS = {'football-tickets': 'football', 'sports/football': 'football', 'competitions': 'football',
          'tournament-tickets': 'football', 'artists': 'artists', 'concerts-tickets': 'artists',
          'sports': 'sports', 'sports-tickets': 'sports', 'other-tickets': 'other'}


def translator():
    from .arabic_home import arabic_home_copy
    copy = {**menu_defaults(), **arabic_home_copy()}
    names = fetch_catalog_name_map('ar')

    @lru_cache(maxsize=4096)
    def translate(value):
        if not value:
            return ''
        seeded = copy.get(' '.join(value.split()).casefold())
        if seeded:
            return seeded
        if value in LABELS:
            return LABELS[value]
        formatted = sports_title(' '.join(value.split()), translate)
        if formatted:
            return formatted
        match = re.split(r'\s+(?:vs\.?|ضد)\s+', value, maxsplit=1, flags=re.I)
        if len(match) == 2:
            return ' ضد '.join(translate(part) for part in match)
        result = localize_display_label(value, 'ar', names)
        if re.search('[a-zA-Z]', result):
            for term in ('ABN AMRO Open', 'Session', 'morning/afternoon', 'evening', 'Oasis'):
                result = result.replace(term, LABELS[term])
        return result
    return translate


def default_layout(site):
    menus = site['menus']
    header = []
    if menus['header']['visible']:
        for row in menus['header']['items']:
            key = row['href'].removeprefix('/en/').rstrip('/')
            if key not in ('cities', 'city', 'venues', 'stadiums'):
                header.append({**row, 'kind': PANELS.get(key, 'link')})
        if not any(row['kind'] == 'other' or row['href']=='/en/advance-search' for row in header):
            header.append({'title': 'Other tickets', 'href': '/en/advance-search', 'kind': 'other'})
    footer = []
    for key in FOOTERS:
        if key not in menus:
            continue
        menu = menus[key]
        footer.append({'title': menu['heading'], 'visible': menu['visible'],
                       'kind': 'strip' if key == 'footer_cities' else 'column',
                       'source': key, 'items': []})
    groups = {key: {'title': title, 'ar': ar, 'items': []} for key, (title, ar) in GROUPS.items()}
    groups['discover']['items'] = [
        {'title': 'About us', 'ar': 'من نحن', 'href': '/en/about-us'},
        {'title': 'Contact us', 'ar': 'اتصل بنا', 'href': '/en/contact-us'}]
    copy = {key: {'title': site.get(key, default), 'ar': ar if site.get(key, default) == default else ''}
            for key, (default, ar) in COPY.items()}
    copy['cta_label']['href'] = site.get('cta_url') or '/en/advance-search'
    return {'header': header, 'groups': groups, 'footer': footer, 'copy': copy, 'actions': [
        {'title': 'Sell tickets', 'ar': 'بيع التذاكر', 'href': '/en/sell', 'kind': 'sell'},
        {'title': 'Track order', 'ar': 'تتبع الطلب', 'href': '/en/trackorder', 'kind': 'track'},
        {'title': 'Help centre', 'ar': 'مركز المساعدة', 'href': '/en/faq', 'kind': 'help'}]}


def expand_layout(site, saved, *, edit=False):
    layout = deepcopy(saved) if saved else default_layout(site)
    for column in layout['footer']:
        if column.get('source'):
            column['items'] = deepcopy(site['menus'].get(column['source'], {}).get('items', []))
    if edit:
        translate = translator()

        def populate(row):
            if 'title' in row and not row.get('ar'):
                row['ar'] = translate(row['title'])
            for child in row.get('items', []):
                populate(child)

        for row in [*layout['header'], *layout['actions'], *layout['footer'],
                    *layout['groups'].values(), *layout['copy'].values()]:
            populate(row)
    return layout


def localized_layout(data, locale):
    """Also upgrade already published layout snapshots without a new seed."""
    translate = translator() if locale == 'ar' else None
    layout = expand_layout(data['site'], data.get('menu_layout'))

    def public(row):
        row.pop('source', None)
        ar = row.pop('ar', '')
        if translate and (ar or row.get('title')):
            title = row.get('title', '')
            row['title'] = ar or data.get('arabic_home', {}).get(title.strip().lower()) or translate(title)
        if 'items' in row:
            row['items'] = [public(child) for child in row['items']]
        return row

    previous = None
    for column in layout['footer']:
        if column.get('visible', True) and column['items']:
            if previous == 'footer_legal' and column.get('source') == 'footer_support':
                column['stack'] = True
            previous = column.get('source')
    for key in ('header', 'footer', 'actions'):
        layout[key] = [public(row) for row in layout[key] if row.get('visible', True)]
    for key in ('groups', 'copy'):
        layout[key] = {name: public(row) for name, row in layout[key].items()}
    layout['branches'] = {parent: [public(item) for item in rows] for parent, rows in layout.get('branches', {}).items()}
    data['menu_layout'] = layout
    if translate:
        for rows in [*data.get('navigation_groups', {}).values(), data.get('city_entries', [])]:
            for row in rows:
                row['name'] = translate(row['name'])
                if row.get('detail'):
                    row['detail'] = translate(row['detail'])
    return data


def layout_bytes(stored, locale):
    response = json.loads(stored)
    if response.get('data', {}).get('site', {}).get('menus'):
        localized_layout(response['data'], locale)
    return json.dumps(response, ensure_ascii=False, separators=(',', ':')).encode()


def translate_navigation(payload):
    translate = translator()
    for key in ('sports', 'artists', 'cities', 'venues', 'clubs', 'competition_cards'):
        for card in payload.get(key, []):
            card['name'] = translate(card['name'])
            if card.get('detail'):
                card['detail'] = translate(card['detail'])
    for event in payload['events']:
        for field in ('match_name', 'stadium_name', 'city_name'):
            if event.get(field):
                event[field] = translate(event[field])
