"""Reconstruct v1/v2 defaults for exact comparison with saved CMS copy only."""
from .venue_copy import AR_FACT_LABELS, visit_notes


def venue_copy(venue, slug, fact_rows, seat_map, locale):
    arabic = locale == 'ar'

    def say(en, ar):
        return ar if arabic else en

    notes = {section: say(*pair) for section, pair in visit_notes().get(slug, {}).items()}
    facts = {key.lower(): value.strip().rstrip('.') for key, value in fact_rows if value}

    def fact(*keys):
        return next((facts[key] for key in keys if facts.get(key)), '')

    name = venue.name
    city = venue.city_name
    home = fact('home team', 'home teams', 'home club', 'home clubs', 'primary tenant', 'current home club')
    capacity = fact('capacity', 'seating capacity', 'current capacity', 'maximum capacity')
    opening = fact('opened', 'in use since')
    location = fact('address', 'location') or venue.address
    transit = [(k, v) for k, v in fact_rows if k.lower().startswith('nearest ') and
               any(word in k.lower() for word in ('station', 'train', 'tram', 'metro', 'tube', 'rail', 'transport', 'airport', 'cercan'))]
    summary = notes.get('overview')
    if not summary:
        if home:
            summary = say(f'Planning a home game at {name}? Look for {home} in the fixtures, then choose a date to see which sections are on sale.',
                          f'إذا أردت حضور مباراة على ملعب {name}، فابحث في الجدول عن {home} ثم اختر التاريخ للاطّلاع على المدرجات المتاحة.')
        elif city:
            summary = say(f'If you’re heading to {name} in {city}, start with the date on your ticket. The event listing gives you the seating options for that visit.',
                          f'إذا كنت تخطّط لزيارة {name} في {city}، اختر موعد الفعالية من الجدول للاطّلاع على خيارات المقاعد الخاصة بها.')
        else:
            summary = say(f'Planning a visit to {name}? Choose your event to see the seats on offer and use the location below to plan your arrival.',
                          f'هل تخطّط لزيارة {name}؟ اختر فعاليتك للاطّلاع على المقاعد المتاحة واستعن بالموقع أدناه لترتيب وصولك.')

    groups = {}

    def article(section, *paragraphs):
        paragraphs = [notes[section]] if section in notes else [p for p in paragraphs if p]
        if paragraphs:
            groups[section] = [{'blocks': [{'type': 'paragraph', 'text': p} for p in paragraphs]}]

    ends = fact('home end', 'home ends', 'home sectors', 'home support', 'standing terrace')
    away = fact('away end', 'away section')
    stands = fact('stands', 'main stands', 'main stand', 'seating tiers')
    section_names = list(dict.fromkeys(str(c['category_name']).strip() for c in seat_map.get('categories', [])
                                      if c.get('category_name') and str(c['category_name']).strip()))
    seat_text = []
    if ends:
        seat_text.append(say(f'The home support gathers here: {ends}.', f'يشجّع جمهور الفريق المضيف من هذه المنطقة: {ends}.'))
    if away:
        seat_text.append(say(f'The visiting allocation is listed as {away}. Check the block on your match ticket.', f'المنطقة المخصّصة للجمهور الزائر هي {away}. تحقّق من رقم المدرج على تذكرتك.'))
    if stands:
        seat_text.append(say(f'When reading the plan, look for these areas: {stands}.', f'عند قراءة خريطة المقاعد ابحث عن هذه المناطق: {stands}.'))
    if not seat_text and section_names:
        names = say(', ', '، ').join(section_names[:4])
        seat_text.append(say(f'On the {name} plan you’ll find categories including {names}. Match the category and block to the listing for your date.',
                             f'من فئات المقاعد على خريطة {name}: {names}. طابق الفئة ورقم المدرج مع تفاصيل الموعد المختار.'))
    if not seat_text and seat_map.get('svg_url'):
        seat_text.append(say('Find your section on the plan below, then open the event to compare its available blocks.',
                             'حدّد مدرجك على الخريطة أدناه ثم افتح صفحة الفعالية لمقارنة أقسام المقاعد المتاحة.'))
    article('seating', *seat_text)

    premium = fact('premium products', 'hospitality')
    if not premium:
        premium = say(', ', '، ').join(s for s in section_names if any(word in s.lower() for word in ('hospitality', 'lounge', 'suite', 'vip')))[:250]
    article('hospitality', premium and say(f'Look for {premium} when comparing packages. Read the individual listing for the seat location, food, drinks and entry arrangements.',
                                           f'ابحث عن {premium} عند مقارنة الباقات. تعرض تفاصيل كل تذكرة موقع المقعد وخيارات الطعام والشراب وترتيبات الدخول.'))
    article('facilities', say('If you need a step-free route, ask about the whole journey from the entrance to your seat. Confirm companion seating and the nearest accessible toilet for your block before you book.',
                              'إذا احتجت إلى مسار دون درج، تحقّق من الطريق بين البوابة والمقعد. واسأل قبل الحجز عن مقعد المرافق وأقرب دورة مياه مهيّأة لمدرجك.'))
    travel = [say(f'{key}: {value}.', f'{AR_FACT_LABELS.get(key.lower(), key)}: {value}.') for key, value in transit]
    if travel:
        travel.append(say('Check the return service against the expected finish time, especially for an evening event.',
                          'قارن مواعيد رحلة العودة بالوقت المتوقع لنهاية الفعالية، خصوصاً في المواعيد المسائية.'))
    article('travel', ' '.join(travel))

    milestones = []
    if opening:
        milestones.append(say(f'The opening of {name} is recorded as {opening}.', f'يرجع افتتاح {name} إلى {opening}.'))
    former = fact('previous ground', 'previous grounds', 'previous home', 'former names')
    if former:
        key = next(k for k in ('previous ground', 'previous grounds', 'previous home', 'former names') if facts.get(k))
        milestones.append(say(f'{"Earlier names" if key == "former names" else "Previous home"}: {former}.',
                              f'{"الأسماء السابقة" if key == "former names" else "الملعب السابق"}: {former}.'))
    architect = fact('architect', 'architects', 'original architect')
    if architect:
        milestones.append(say(f'The stadium design is credited to {architect}.', f'يحمل تصميم الملعب توقيع {architect}.'))
    article('history', ' '.join(milestones))
    qa = []

    def question(q, a):
        qa.extend([{'type': 'heading', 'text': q}, {'type': 'paragraph', 'text': a}])

    if capacity:
        question(say(f'How many people can {name} hold?', f'ما سعة {name}؟'),
                 say(f'The listed capacity is {capacity}. The seats released for a particular event depend on its layout.',
                     f'السعة المدرجة هي {capacity}. ويعتمد عدد المقاعد المطروحة لكل فعالية على توزيعها.'))
    if 'travel' in notes:
        if slug == 'adelaide-oval':
            question(say('Can I walk from Adelaide Railway Station?', 'هل يمكنني الوصول سيراً من محطة قطارات أديلايد؟'),
                     say('Yes. Take Riverbank Bridge across the Torrens. The walk is about 600 metres.', 'نعم، اعبر جسر ريفربانك فوق نهر تورنز. يبلغ طول المسار نحو 600 متر.'))
    elif transit:
        question(say('Which transport connection should I look up?', 'ما أقرب وسيلة نقل يمكنني البحث عنها؟'),
                 say(f'{transit[0][1]}. Check the event-day timetable before setting off.',
                     f'{transit[0][1]}. راجع جدول الخدمة ليوم الفعالية قبل الانطلاق.'))
    if location and not transit:
        question(say('Which address should I use for directions?', 'ما العنوان الذي أستخدمه للوصول؟'),
                 say(f'Use {location}. Check the entrance on your ticket for the final part of the journey.',
                     f'استخدم العنوان {location}. وللجزء الأخير من الطريق راجع البوابة المدوّنة على تذكرتك.'))
    question(say(f'Where can I compare seats for an event at {name}?', f'أين أقارن المقاعد المتاحة لفعالية في {name}؟'),
             say('Open your date in the event list. Each ticket option shows its own seating details, so you can compare the areas available for that performance or fixture.',
                 'اختر الموعد في جدول الفعاليات. تعرض كل تذكرة بيانات مقاعدها، ما يتيح لك مقارنة المناطق المتاحة لتلك المباراة أو ذلك العرض.'))
    groups['faq'] = [{'blocks': qa}]
    return summary, groups


def add_visit_planner(data, venue, slug, locale):
    """Fill new guide topics on both saved and file-backed guides, respecting CMS overrides."""
    ar = locale == 'ar'
    groups = data.setdefault('sections', {})
    note = visit_notes().get(slug, {}).get('landmark')
    if note and 'landmark' not in groups:
        groups['landmark'] = [{'blocks': [{'type': 'paragraph', 'text': note[int(ar)]}]}]
    if 'visit' in groups:
        return data
    entries = []

    def entry(title, text):
        entries.append({'title': title, 'blocks': [{'type': 'paragraph', 'text': text}]})

    if venue.timezone:
        zone = venue.timezone.replace('_', ' ')
        entry('توقيت الزيارة' if ar else 'Timing your visit',
              f'المنطقة الزمنية المسجّلة للمكان هي {zone}. إذا كنت قادماً من الخارج، فراجع المنطقة الزمنية بجوار موعد الفعالية قبل إضافته إلى التقويم. قد يسبق فتح الأبواب بداية العرض.'
              if ar else f'The venue’s time zone is {zone}. If you are travelling from abroad, check the zone shown alongside the event time before saving it to your calendar. Doors can open earlier than the advertised start.')
    entry('لقاء مجموعتك' if ar else 'Meeting your group',
          'اتفقوا على نقطة لقاء يسهل وصفها خارج منطقة فحص التذاكر. إذا كانت تذاكركم تحمل مداخل مختلفة، فحدّدوا أيضاً مكان اللقاء بعد الفعالية وأرسلوا موقعه إلى الجميع قبل الدخول.'
          if ar else 'Pick a meeting point you can describe from the street, outside the ticket checks. If your tickets show different entrances, agree where to meet afterwards and share that pin with everyone before you go in.')
    entry('زيارة مع الأطفال' if ar else 'Bringing children',
          'راجع الحد الأدنى للعمر في تفاصيل الفعالية، فقد تختلف قواعد الوقوف عن قواعد الجلوس. تحقّق مما إذا كان الطفل يحتاج إلى تذكرة مستقلة، واسأل عن مكان ترْك عربة الطفل قبل إحضارها.'
          if ar else 'Look up the age rules for your specific event and section. A standing ticket may have a different minimum age from a seated one. Check whether each child needs a ticket and where a pushchair can be left before bringing one.')
    groups['visit'] = entries
    return data


def enrich_venue_guide(data, locale='en'):
    """Add practical visitor guidance without replacing an editor's existing copy."""
    from copy import deepcopy
    result = deepcopy(data)
    ar = locale == 'ar'
    name = result['name']
    additions = [
        ('seating', 'Choosing your seats', 'اختيار المقاعد',
         f'Compare the stand, tier and block on each {name} ticket listing, rather than relying on the category name alone. Check whether the view is restricted, whether seats are together and whether the ticket is seated or standing. For a match, confirm any home or away supporter restrictions before choosing your section.',
         f'قارن المدرج والطابق والقسم في كل عرض تذاكر لـ{name} ولا تعتمد على اسم الفئة وحده. تحقّق من قيود الرؤية وتجاور المقاعد وما إذا كانت التذكرة لمقعد أو لمنطقة وقوف، ومن قيود جمهور الفريق المضيف أو الزائر في المباريات.'),
        ('hospitality', 'Compare what is included', 'قارن الخدمات المشمولة',
         'Hospitality benefits depend on the specific package. Check the match seat, lounge location, access times, food and drink inclusions, and any dress code in the listing. Do not assume that a VIP label includes parking, a private suite or a meal; ask for confirmation if an inclusion matters to your visit.',
         'تختلف خدمات الضيافة حسب الباقة. راجع موقع المقعد والصالة وأوقات الدخول والطعام والمشروبات وقواعد اللباس. لا تفترض أن فئة VIP تشمل موقف سيارة أو جناحاً خاصاً أو وجبة؛ اطلب التأكيد إذا كانت هذه الخدمة مهمة لزيارتك.'),
        ('facilities', 'Prepare for entry', 'الاستعداد للدخول',
         'Review the event organiser’s current bag policy and prohibited items before travelling. Check how your ticket will be delivered and whether it must be displayed in an app or printed. Allow time for ticket checks and security, and follow the entrance printed on your ticket rather than the nearest stadium gate.',
         'راجع سياسة الحقائب والأغراض المحظورة لدى منظّم الفعالية قبل السفر. تحقّق من طريقة تسليم التذكرة وما إذا كانت تُعرض في تطبيق أو تُطبع. خصّص وقتاً لفحص التذاكر والأمن، واتبع البوابة المدوّنة على تذكرتك.'),
        ('travel', 'Plan your arrival and return', 'خطّط للوصول والعودة',
         f'Use the location map to plan your journey to {name}, then check your ticket for the correct entrance. Event-day road closures, transport changes and queues can affect the final part of the trip. Check the last return service before setting off; if driving, confirm parking availability and booking requirements with the venue or car-park operator.',
         f'استخدم الخريطة لتخطيط رحلتك إلى {name} ثم راجع بوابة الدخول على تذكرتك. قد تؤثر إغلاقات الطرق وتغييرات النقل والطوابير على الوصول. تحقّق من آخر رحلة عودة، وإذا كنت تقود فاستفسر عن توفر المواقف وشروط حجزها.'),
    ]
    additions.extend([
        ('seating', 'View, comfort and group bookings', 'الرؤية والراحة وحجز المجموعات',
         'A lower seat can bring you closer to the action, while a higher tier may make the overall layout easier to follow. The best option depends on the event configuration and your preferences. Review any restricted-view note before paying. If travelling together, check that the listing explicitly offers adjacent seats; separate purchases may be allocated to different rows or blocks.',
         'قد يقرّبك المقعد المنخفض من الحدث بينما يسهّل الطابق الأعلى متابعة التوزيع العام. يعتمد الاختيار على إعداد الفعالية وتفضيلاتك. راجع قيود الرؤية قبل الدفع، وتأكّد من أن العرض يذكر مقاعد متجاورة إذا كنتم مجموعة؛ فقد تقع الحجوزات المنفصلة في صفوف أو أقسام مختلفة.'),
        ('facilities', 'Accessibility and personal requirements', 'سهولة الوصول والاحتياجات الشخصية',
         'Before booking, describe any mobility, sensory or medical requirements to the venue or support team. Ask about the route from your arrival point to the seat, accessible entrances, lifts, companion tickets and toilet facilities. An ordinary seated ticket is not confirmation of a wheelchair space. For medication or essential equipment, check the venue’s entry procedure in advance.',
         'قبل الحجز، وضّح أي احتياجات حركية أو حسية أو طبية للملعب أو فريق الدعم. اسأل عن الطريق إلى المقعد والبوابات المهيّأة والمصاعد وتذاكر المرافق ودورات المياه. تذكرة المقعد العادية لا تؤكد توفر مكان لكرسي متحرك. وللأدوية أو المعدات الضرورية، تحقّق من إجراءات الدخول مسبقاً.'),
        ('travel', 'Your matchday checklist', 'قائمة الاستعداد ليوم الفعالية',
         'Recheck the scheduled date and start time before committing to travel, then check again close to the event. Keep the ticket delivery instructions, booking reference and support contact available on your phone. Charge the device you will use for entry and confirm whether the ticket requires a live app. Leave a margin between the expected finish and your train, flight or onward booking.',
         'راجع التاريخ ووقت البداية قبل حجز السفر ومرة أخرى قرب موعد الفعالية. احتفظ بتعليمات تسليم التذكرة ومرجع الحجز ووسيلة الاتصال بالدعم على هاتفك. اشحن الجهاز المستخدم للدخول وتأكّد مما إذا كانت التذكرة تتطلب تطبيقاً متصلاً. واترك هامشاً بين نهاية الفعالية المتوقعة وموعد القطار أو الطائرة.')
    ])
    from django.utils.text import slugify
    notes = visit_notes().get(slugify(name), {})
    for key in ('overview', 'history', 'travel'):
        if key in notes:
            en, arabic = notes[key]
            additions.append((key, 'About ' + name if key == 'overview' else 'Venue background' if key == 'history' else 'Local travel information',
                              'عن ' + name if key == 'overview' else 'تاريخ المكان' if key == 'history' else 'معلومات الوصول المحلية', en, arabic))
    groups = result.setdefault('sections', {})
    for key, en_title, ar_title, en, arabic in additions:
        title = ar_title if ar else en_title
        sections = groups.setdefault(key, [])
        text = arabic if ar else en
        present = result.get('summary') == text or any(b.get('text') == text for section in sections for b in section.get('blocks', []))
        if not present and not any(section.get('title') == title for section in sections):
            sections.append({'title': title, 'blocks': [{'type': 'paragraph', 'text': arabic if ar else en}]})
    faq = groups.setdefault('faq', [])
    questions = [
        ('Are seats together when I buy several tickets?', 'هل تكون المقاعد متجاورة عند شراء عدة تذاكر؟',
         'Check the seating promise on the individual listing before booking. Buying the same category does not by itself confirm that separate orders will be together. Ask support before paying if adjacent seating is essential.',
         'راجع ضمان تجاور المقاعد في العرض قبل الحجز. شراء الفئة نفسها لا يؤكد تجاور طلبات منفصلة. اسأل الدعم قبل الدفع إذا كان الجلوس معاً ضرورياً.'),
        ('Does my ticket include a stadium tour or hospitality?', 'هل تشمل التذكرة جولة أو ضيافة؟',
         'Only the inclusions stated in your ticket listing are part of the booking. Tours, meals, lounge access and parking may be sold separately. Review the package details rather than relying on the category name.',
         'يشمل الحجز الخدمات المذكورة في عرض التذكرة فقط. قد تُباع الجولات والوجبات ودخول الصالات والمواقف منفصلة. راجع تفاصيل الباقة ولا تعتمد على اسم الفئة.'),
        ('What should I check before travelling?', 'ما الذي أتحقّق منه قبل السفر؟',
         'Confirm the latest event date, start time, ticket delivery method and entrance. Read the organiser’s current bag and entry rules, and check transport for both the outward and return journeys.',
         'أكّد آخر تاريخ ووقت للفعالية وطريقة تسليم التذكرة وبوابة الدخول. راجع قواعد الحقائب والدخول الحالية وتحقّق من المواصلات ذهاباً وعودة.'),
        ('How do I arrange accessible seating?', 'كيف أرتّب مقاعد مهيّأة؟',
         'Contact the venue or support team before booking to confirm a suitable space, companion arrangements and the route to your seat. Availability and eligibility requirements depend on the event and ticket type.',
         'تواصل مع الملعب أو الدعم قبل الحجز لتأكيد المكان المناسب وترتيبات المرافق والطريق إلى المقعد. يعتمد التوفر وشروط الأهلية على الفعالية ونوع التذكرة.')]
    existing = {b.get('text') for section in faq for b in section.get('blocks', []) if b.get('type') == 'heading'}
    for en, arabic, answer, ar_answer in questions:
        title = arabic if ar else en
        if title not in existing:
            faq.append({'blocks': [{'type': 'heading', 'text': title}, {'type': 'paragraph', 'text': ar_answer if ar else answer}]})
    return result
