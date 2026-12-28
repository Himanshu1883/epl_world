"""Bilingual city guides. Editorial sections are seedable; listings stay live."""
import csv
from functools import lru_cache

from cms.models import SitePage
from .guides import entry
from .models import GuideEntry
from .venue_guides import CONTENT, read_pack


VISIT_DETAIL_FIELDS = ('walk', 'neighbourhoods', 'meal', 'arrival')


@lru_cache(maxsize=1)
def city_notes():
    notes = {}
    for filename in ('city_visit_notes.tsv', 'city_visit_details.tsv', 'city_visit_faq.tsv'):
        with (CONTENT / filename).open(encoding='utf-8', newline='') as source:
            for row in csv.DictReader(source, delimiter='\t'):
                notes.setdefault(row['slug'], {}).update(row)
    return notes


def editorial(city, locale):
    row = city_notes().get(city.path.split('/')[-1], {})
    ar = locale == 'ar'
    name = city.name
    stop = row.get(f'stop_{locale}', '')
    overview = row.get(f'overview_{locale}') or (
        f'ابدأ زيارتك إلى {name} باختيار الفعالية وتحديد مكانها على الخريطة. بعدها يمكنك اختيار نقطة لقاء قريبة ومسار العودة.'
        if ar else f'Choose your date in {name} and locate the venue on the map. Once you have the address, you can pick a nearby meeting place and plan the trip back.')
    return {
        'overview': overview, 'stop': stop, 'country': row.get('country', ''),
        **{field: row[f'{field}_{locale}'] for field in VISIT_DETAIL_FIELDS if row.get(f'{field}_{locale}')},
        'food': row.get(f'food_{locale}', ''),
        'venue_slugs': list(filter(None, row.get('venues', '').split(','))),
        'travel': row.get(f'travel_{locale}', ''), 'stay': row.get(f'stay_{locale}', ''),
        'faq': [{
            'question': row.get(f'question_{locale}') or (f'أين أجد فعاليات {name}؟' if ar else f'Where can I see what’s on in {name}?'),
            'answer': row.get(f'answer_{locale}') or (
                f'يعرض جدول {name} مكان كل فعالية وتاريخها. افتح الموعد للاطّلاع على التذاكر.' if ar else
                f'The {name} calendar lists each event with its venue and date. Select a date to see its ticket options.'),
        }],
    }


def _original_defaults(city, locale, stop):
    """Exact first-release values, only for recognising unedited CMS fields."""
    name = city.name
    ar = locale == 'ar'
    return {
        'travel': ('ابحث عن الطريق إلى مدخل الفعالية نفسه. ولرحلة العودة، احفظ اسم المحطة واتجاه السير، ثم راجع آخر خدمة تناسب موعد الانتهاء.'
                   if ar else 'Look up the journey to the entrance on your booking. For the return, save the stop name and direction of travel, then check which departures run after the event finishes.'),
        'stay': (f'عند مقارنة أماكن الإقامة في {name}، جرّب الرحلة من باب الفعالية إلى الفندق في وقت الانتهاء المتوقع. وإذا كان قطارك مبكراً في اليوم التالي فاحسب رحلة المحطة أيضاً.'
                 if ar else f'When comparing places to stay in {name}, try the journey from the venue to the hotel at the expected finish time. If you have an early train the next day, compare the morning journey too.'),
        'faq': [
            {'question': 'كيف أرتّب جولة قصيرة قبل الفعالية؟' if ar else 'How can I fit in a stop before the event?',
             'answer': ((f'ابدأ من {stop} وحدّد وقت المغادرة بحسب بوابة الدخول الواردة في التذكرة.' if ar else
                         f'Start at {stop} and work backwards from the entry time on your ticket. Leave the longer part of the outing for a day without a fixed start time.')
                        if stop else ('اختر مكاناً قريباً من وجهتك وحدّد موعد المغادرة إلى البوابة.' if ar else
                                      'Choose one stop near the venue and set a time to leave for your gate.'))},
            {'question': 'أين أتحقق من إمكانية الوصول؟' if ar else 'Where do I check step-free access?',
             'answer': ('راجع مدخل الوصول في خطة المكان ثم تحقّق من المصاعد في محطات رحلتي الذهاب والعودة. استفسر من المكان عن نقطة إنزال قريبة إذا احتجت إليها.'
                        if ar else 'Start with the accessible entrance on the venue plan. Check lift access at the stops on both legs of your trip and ask the venue for its drop-off point if you need one.')},
        ],
    }


def refresh_city_copy(city, locale, saved, defaults):
    """Use the local arrival and neighbourhood notes in place of the common footers."""
    original = _original_defaults(city, locale, saved.get('stop', defaults['stop']))
    result = {**defaults, **saved}
    for key, lead in (('stay', 'neighbourhoods'), ('travel', 'arrival')):
        # Earlier releases saved the whole local note as one field, followed by a shared footer.
        original_note = ' '.join((defaults.get(lead, ''), defaults[key])).strip()
        if key not in saved or saved[key] == original[key]:
            if original_note and saved.get(lead) == original_note:
                result[lead] = defaults[lead]
            # Do not append part of a stock paragraph to a custom or deliberately blank field.
            result[key] = defaults[key] if result.get(lead) == defaults.get(lead) else ''
    if 'faq' in saved:
        # Keep individual questions added or revised by editors, even in a mixed list.
        previous = original['faq']
        result['faq'] = []
        for item in saved['faq']:
            if item in previous:
                if item == previous[0]:
                    result['faq'].extend(defaults['faq'])
            else:
                result['faq'].append(item)
    return result


def city_pages(city):
    return SitePage.objects.filter(page_type=SitePage.TYPE_ENTITY_DETAIL,
                                   extra__entity_kind='city', extra__guide_path=city.path)


def build_city_guide(city, locale):
    locale = 'ar' if locale == 'ar' else 'en'
    page = city_pages(city).order_by('pk').first()
    if page and not page.is_published:
        return None
    data = editorial(city, locale)
    if page:
        section = page.sections.filter(key='city-guide-' + locale).first()
        if section:
            if not section.is_visible:
                return None
            data = refresh_city_copy(city, locale, section.extra.get('guide', {}), data)
            data['overview'] = section.body
    paths = ['venues/' + slug for slug in data.pop('venue_slugs')]
    venues = GuideEntry.objects.filter(kind='venues').in_bulk(paths) if paths else {}
    data['venues'] = [entry(venues[path]) for path in paths if path in venues]
    photos = {}
    if venues:
        # The existing venue packs retain photographer and licence metadata.
        for filename in ('venue_references.json', 'venue_details.json'):
            file = CONTENT / filename
            pack = read_pack(file, file.stat().st_mtime_ns)
            for path in paths:
                venue = venues.get(path)
                if venue:
                    for photo in pack.get(venue.source_id, {}).get('gallery', []):
                        if photo.get('url'):
                            photos.setdefault(photo['url'], photo)
    data['gallery'] = list(photos.values())[:8]
    return data
