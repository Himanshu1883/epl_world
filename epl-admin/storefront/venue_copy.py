"""Compose visitor guides from first-party copy and venue-specific facts."""
import csv
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=2)
def visit_notes(filename='venue_visit_notes.tsv'):
    path = Path(__file__).resolve().parents[1] / 'cms/content' / filename
    notes = {}
    with path.open(encoding='utf-8', newline='') as handle:
        for row in csv.DictReader(handle, delimiter='\t'):
            for slug in row['slug'].split('|'):
                notes.setdefault(slug, {})[row['section']] = (row['en'], row['ar'])
    return notes


AR_FACT_LABELS = {
    'opened': 'الافتتاح', 'capacity': 'السعة', 'full name': 'الاسم الكامل', 'surface': 'أرضية اللعب',
    'home club': 'النادي المضيف', 'home clubs': 'الأندية المضيفة', 'home teams': 'الفرق المضيفة',
    'address': 'العنوان', 'location': 'الموقع', 'main sports': 'الرياضات الرئيسية',
    'architect': 'المعماري', 'home end': 'مدرج الجمهور المضيف', 'previous ground': 'الملعب السابق',
    'record attendance': 'أعلى حضور', 'nearest station': 'أقرب محطة', 'nearest stations': 'المحطات القريبة',
    'nearest metro': 'أقرب مترو', 'nearest airport': 'أقرب مطار', 'nearest tram': 'أقرب ترام',
    'nearest transport': 'وسائل النقل القريبة', 'nearest tube': 'أقرب محطة مترو',
    'owner': 'المالك', 'notable': 'من أبرز المعالم', 'redevelopment completed': 'اكتمال التطوير',
}


SEED_SOURCE = 'venue-guides-v3'
PREVIOUS_SEEDS = {'venue-guides-v1', 'venue-guides-v2'}


def correct_identity(data, slug, locale):
    """The Vienna supplier pack originally contained Turin's entire facts table."""
    if slug != 'allianz-stadion':
        return
    rows = _fact_rows(data)
    if not any(key.lower() == 'full name' and 'Juventus Stadium' in value for key, value in rows):
        return
    ar = locale == 'ar'
    address = 'Gerhard-Hanappi-Platz 1, 1140 Wien, Austria'
    correct = {
        'Full Name': 'Allianz Stadion', 'Address': address,
        'Capacity': '26,000 مع الوقوف، 24,000 بالجلوس فقط' if ar else '26,000 including standing, 24,000 all-seated',
        'Opened': '16 يوليو 2016' if ar else '16 July 2016', 'Home Club': 'SK Rapid Wien',
        'Nearest station': 'Hütteldorf (U4)', 'Previous Ground': 'Gerhard-Hanappi-Stadion',
    }
    # Preserve other fields that a CMS editor may have added to the imported table.
    replaced = {k.lower() for k in correct} | {'architect', 'surface', 'construction cost', 'record attendance'}
    replaced.update(ar for en, ar in AR_FACT_LABELS.items() if en in replaced)
    additions = [pair for pair in data['facts'] if pair[0].lower() not in replaced]
    data['facts'] = [[AR_FACT_LABELS.get(k.lower(), k) if ar else k, v] for k, v in correct.items()] + additions
    if not data.get('address') or 'Turin' in data['address']:
        data['address'] = address
    if not data.get('capacity') or data['capacity'] in (41500, 41700):
        data['capacity'] = 26000


PREMIUM = re.compile(r'\b(vip|hospitality|premium|business|lounge|suite[s]?|executive|club level|paddock club|palcos?)\b', re.I)
ACCESS = re.compile(r'wheelchair|accessible|rollstuhl|fauteuil|disability', re.I)
NON_SEATING = re.compile(r'^(?:na|n/a|field(?: disabled)?|pitch|press|gray.*|grey.*|stage|map|unknown|disabled|other)$', re.I)


def _areas(venue, seat_map):
    """Map labels are location examples only. Never treat a block count as availability."""
    labels = {str(c['category_id']): c.get('category_name') for c in seat_map.get('categories', []) if 'category_id' in c}
    areas = defaultdict(set)
    for category in seat_map.get('categories', []):
        label = category.get('category_name')
        if label and not NON_SEATING.fullmatch(label.strip()):
            areas[label.strip()]
    for row in getattr(venue, 'blocks', None) or seat_map.get('blocks') or []:
        if not isinstance(row, dict):
            continue
        label = (row.get('category_name') or labels.get(str(row.get('category_id'))) or '').strip()
        if not label or NON_SEATING.fullmatch(label):
            continue
        section = str(row.get('section') or row.get('full_block_name') or '')
        # SVG suffixes such as noval-1 and free-form drawing keys aren't block numbers.
        code = section.rsplit('_', 1)[-1].upper()
        if re.fullmatch(r'[A-Z]{0,3}\d{1,4}[A-Z]?|[A-Z]{1,2}', code):
            areas[label].add(code)
        else:
            areas[label]
    return {key: sorted(values, key=lambda v: (len(v), v)) for key, values in areas.items()}


def _named_packages(venue):
    """Extract only named hospitality spaces, never a promise of package benefits."""
    names = {}
    for block in getattr(venue, 'blocks', None) or []:
        if not isinstance(block, dict) or not PREMIUM.search(block.get('category_name') or ''):
            continue
        key = str(block.get('full_block_name') or '').lower().split('_')[-1]
        if re.fullmatch(r'[a-z]+(?:-[a-z]+){1,5}', key) and re.search(r'-(?:suites?|lounges?|boxes|club|logen|terrace)$', key):
            names[key] = key.replace('-', ' ').title()
    return list(names.values())[:4]


def _fact_rows(data):
    english = {ar: en for en, ar in AR_FACT_LABELS.items()}
    return [(english.get(label, label), value) for label, value in data.get('facts', [])
            if isinstance(label, str) and isinstance(value, str)]


def venue_copy(venue, slug, fact_rows, seat_map, locale):
    ar = locale == 'ar'

    def say(en, arabic):
        return arabic if ar else en

    facts = {key.lower(): value.strip().rstrip('.') for key, value in fact_rows if value}

    def fact(*keys):
        return next((facts[key] for key in keys if facts.get(key)), '')

    name = venue.name
    notes = {key: say(*pair) for key, pair in visit_notes().get(slug, {}).items()}
    notes.update({key: say(*pair) for key, pair in visit_notes('venue_plan_notes.tsv').get(slug, {}).items()})
    home = fact('home club', 'home clubs', 'home team', 'home teams', 'current home club', 'primary tenant')
    capacity = fact('current capacity', 'capacity', 'seating capacity', 'maximum capacity')
    opened = fact('opened', 'in use since')
    location = fact('address', 'location') or getattr(venue, 'address', '')
    stands = fact('stands', 'main stands', 'main stand', 'seating tiers')
    end = fact('home end', 'home ends', 'home sectors', 'home support', 'standing terrace')
    away = fact('away section', 'away end')
    transport = [(k, v) for k, v in facts.items() if k.startswith('nearest ') and
                 any(word in k for word in ('station', 'tram', 'metro', 'tube', 'rail', 'transport', 'train', 'airport', 'cercan', 'hub'))]
    areas = _areas(venue, seat_map)
    premium = [k for k in areas if PREMIUM.search(k)]
    access = [k for k in areas if ACCESS.search(k)]
    general = [k for k in areas if k not in premium + access and not re.search(r'away|visitor|ospiti|gastbereich', k, re.I)]
    visitors = [k for k in areas if k not in general + premium + access]
    numbered = [k for k in general if areas[k]]
    separator = say(', ', '، ')

    def example(key):
        numbers = areas[key]
        return f'{key} ({separator.join(numbers[:2])})' if numbers else key

    groups = {}

    def article(key, *paragraphs):
        texts = [notes[key]] if key in notes else [p for p in paragraphs if p]
        if texts:
            groups[key] = [{'blocks': [{'type': 'paragraph', 'text': p} for p in texts]}]

    opening_date = ('on ' if re.match(r'^\d{1,2} ', opened) else 'in ') + opened
    summary = notes.get('overview')
    if not summary:
        if home and location:
            summary = say(f'{name} is home to {home}. For the ground, use {location}.',
                          f'يستضيف {name} مباريات {home}. عنوان الملعب هو {location}.')
        elif opened and capacity:
            summary = say(f'{name} opened {opening_date}. Its published capacity is {capacity}.',
                          f'افتُتح {name} في {opened} وتبلغ سعته المعلنة {capacity}.')
        elif location:
            summary = say(f'You’ll find {name} at {location}.', f'يقع {name} في {location}.')
        elif numbered:
            key = max(numbered, key=lambda k: len(areas[k]))
            samples = separator.join(areas[key][:3])
            summary = say(f'On the {name} seating chart, look for {samples} in the area marked {key}.',
                          f'على مخطط {name} ابحث عن الرموز {samples} ضمن منطقة {key}.')
        elif general:
            summary = say(f'{name} uses the following ticket groups for this layout — {separator.join(general)}.',
                          f'تظهر في مخطط {name} فئات التذاكر التالية — {separator.join(general)}.')
        else:
            summary = ''

    seating = []
    if end:
        seating.append(say(f'For the home crowd at {name}, look for {end}.',
                           f'للانضمام إلى جمهور الأرض في {name} ابحث عن {end}.'))
    if away:
        seating.append(say(f'At {name} the visiting section is listed as {away}.',
                           f'منطقة جمهور الضيوف في {name} هي {away}.'))
    if stands:
        seating.append(say(f'The {name} seating plan is organised around {stands}.',
                           f'تتوزع أماكن الجلوس في {name} على {stands}.'))
    if numbered:
        first = numbered[0]
        other = next((k for k in numbered[1:] if set(areas[k]).isdisjoint(areas[first])), None)
        if other:
            a, b = example(first), example(other)
            seating.append(say(f'Two points of reference on the {name} plan are {a} and {b}.',
                               f'للتعرّف على توزيع الأقسام في {name}، قارن بين {a} و{b}.'))
        elif not seating:
            codes = separator.join(areas[first][:4])
            seating.append(say(f'On the {name} layout, {first} includes block references {codes}.',
                               f'من رموز الأقسام ضمن {first} على خريطة {name} ما يلي: {codes}.'))
    elif general and not seating:
        choices = separator.join(general[:5])
        seating.append(say(f'The {name} plan uses these admission labels: {choices}.',
                           f'تظهر على خريطة {name} فئات الدخول التالية: {choices}.'))
    article('seating', *seating)
    # A bare "VIP & Hospitality" label adds nothing beyond the map's category list.
    specific = [example(k) for k in premium if areas[k] or k.lower() not in
                ('vip', 'vip & hospitality', 'vip packages', 'category 1 premium', 'premium seating', 'hospitality')]
    products = fact('premium products', 'hospitality') or separator.join(_named_packages(venue) or specific[:4])
    article('hospitality', products and say(f'At {name}, the premium options on the plan include {products}.',
                                            f'من خيارات الضيافة المبيّنة على خريطة {name} فئة {products}.'))
    accessible = separator.join(example(k) for k in access)
    roof = fact('roof')
    article('facilities',
            accessible and say(f'The {name} plan marks accessible areas as {accessible}.',
                               f'تظهر المناطق المهيأة في {name} تحت اسم {accessible}.'),
            roof and say(f'The roof at {name} is described as {roof}.', f'وصف سقف {name} هو {roof}.'))
    travel = [say(f'{key.capitalize()} for {name} — {value}.',
                  f'{AR_FACT_LABELS.get(key, "نقطة مواصلات قريبة")} للوصول إلى {name} — {value}.')
              for key, value in transport]
    article('travel', *travel)
    article('landmark')
    former = fact('previous ground', 'previous home', 'previous grounds')
    design = fact('architect', 'architects', 'original architect')
    record = fact('record attendance')
    milestones = []
    if opened and 'overview' in notes:
        milestones.append(say(f'{name} opened {opening_date}.', f'افتُتح {name} في {opened}.'))
    if former:
        milestones.append(say(f'Before {name}, the club played at {former}.', f'قبل الانتقال إلى {name} لعب النادي في {former}.'))
    if design:
        milestones.append(say(f'The design of {name} is credited to {design}.', f'صمّم {name} المعماري {design}.'))
    if record:
        milestones.append(say(f'The attendance record at {name} stands at {record}.', f'سجل {name} حضوراً قياسياً بلغ {record}.'))
    article('history', ' '.join(milestones))
    article('visit')

    questions = []

    def question(en, arabic, answer_en, answer_ar):
        questions.append({'blocks': [{'type': 'heading', 'text': say(en, arabic)},
                                     {'type': 'paragraph', 'text': say(answer_en, answer_ar)}]})

    if notes.get('question') and notes.get('answer'):
        question(notes['question'], notes['question'], notes['answer'], notes['answer'])
    if capacity:
        question(f'How many spectators does {name} hold?', f'كم تبلغ سعة {name}؟',
                 f'The listed capacity for {name} is {capacity}.', f'السعة المدرجة لـ{name} هي {capacity}.')
    if visitors and areas[visitors[0]]:
        codes = separator.join(areas[visitors[0]][:4])
        question(f'Which blocks are marked for visitors at {name}?', f'ما الأقسام المحددة للضيوف في {name}؟',
                 f'On the {name} plan, {visitors[0]} includes {codes}. The allocation can change by fixture.',
                 f'تتضمن فئة {visitors[0]} على خريطة {name} الأقسام {codes}، وقد يختلف التخصيص حسب المباراة.')
    if location:
        question(f'What address should I use for {name}?', f'ما عنوان {name}؟',
                 f'For directions to {name}, enter {location}.', f'للوصول إلى {name} أدخل العنوان {location}.')
    if home:
        question(f'Who plays at {name}?', f'من يلعب في {name}؟',
                 f'The home listing for {name} names {home}.', f'يستضيف {name} مباريات {home}.')
    if numbered and len(questions) < 3:
        key = max(numbered, key=lambda k: len(areas[k]))
        code = areas[key][-1]
        question(f'Where is block {code} on the {name} plan?', f'أين يقع القسم {code} في {name}؟',
                 f'Look under {key} for {code} at {name}.', f'ستجد القسم {code} ضمن {key} في {name}.')
    if not questions and general and 'seating' not in notes:
        choices = separator.join(general)
        question(f'Which ticket categories appear on the {name} layout?', f'ما الفئات الموضحة في مخطط {name}؟',
                 f'The standard areas shown for {name} are {choices}.',
                 f'تظهر في مخطط {name} الفئات الأساسية التالية: {choices}.')
    if questions:
        groups['faq'] = questions
    return summary, groups


def _preserve_edits(saved, previous, fresh):
    """Replace only exact seed values. An edited answer keeps its own question."""
    result = dict(fresh)
    for key, articles in saved.items():
        if not articles and key == 'overview' and key not in fresh:
            continue
        if not articles or key not in previous:
            result[key] = articles
            continue
        if articles == previous[key]:
            continue
        custom = [a for a in articles if a not in previous[key]]
        if not custom:
            continue
        if key == 'faq':
            edited = {b.get('text') for a in custom for b in a.get('blocks', []) if b.get('type') == 'heading'}
            custom += [a for a in fresh.get(key, []) if a['blocks'][0]['text'] not in edited]
        else:
            # An editor may have appended a local paragraph to a stock article.
            old_blocks = [b for a in previous[key] for b in a.get('blocks', [])]
            custom = [{**a, 'blocks': [b for b in a['blocks'] if b not in old_blocks]}
                      if len(a.get('blocks', [])) > 1 else a for a in custom]
        result[key] = custom
    return result


def refresh_venue_copy(data, venue, slug, locale, source):
    """Use the same upgrade for live reads and publishing previously seeded pages."""
    if source not in PREVIOUS_SEEDS:
        return data
    from . import _legacy_venue_copy as legacy

    rows = _fact_rows(data)
    plan = data.get('map') or {}
    old_summary, old_groups = legacy.venue_copy(venue, slug, rows, plan, locale)
    old = legacy.enrich_venue_guide({'name': venue.name, 'sections': old_groups}, locale)
    legacy.add_visit_planner(old, venue, slug, locale)
    result = dict(data)
    correct_identity(result, slug, locale)
    summary, groups = venue_copy(venue, slug, _fact_rows(result), plan, locale)
    saved = data.get('sections', {})
    result['sections'] = _preserve_edits(saved, old['sections'], groups)
    if data.get('summary') == old_summary:
        result['summary'] = summary
    return result
