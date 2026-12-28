"""Arabic event display names for numbered sessions and known catalogue labels."""
import re

from cms.i18n import localize_display_label

LATIN = re.compile(r'[A-Za-zÀ-ÖØ-öø-ž]')
SESSION_TERMS = {
    'Roland-Garros': 'رولان غاروس', 'Roland Garros': 'رولان غاروس',
    'Wimbledon': 'ويمبلدون', 'US Open': 'أمريكا المفتوحة',
    'Day Session': 'الجلسة النهارية', 'Evening Session': 'الجلسة المسائية',
    'Night Session': 'الجلسة الليلية', 'Full Day': 'اليوم الكامل',
    'Quarter-Finals': 'ربع النهائي', 'Semi-Finals': 'نصف النهائي',
    'Semi-Final': 'نصف النهائي', 'Quarterfinals': 'ربع النهائي',
    'Semifinals': 'نصف النهائي', 'Final Pack': 'باقة النهائي', 'Final': 'النهائي',
    '1st Round': 'الدور الأول', '2nd Round': 'الدور الثاني',
    '3rd Round': 'الدور الثالث', '4th Round': 'الدور الرابع',
    'Round of 16': 'دور الـ16', 'Session': 'الجلسة', 'Day': 'اليوم',
    "Men's and Ladies'": 'للرجال والسيدات', "Men's and Women's": 'للرجال والسيدات',
    "Women's and Men's": 'للسيدات والرجال', "Men's": 'للرجال',
    "Women's": 'للسيدات', "Ladies'": 'للسيدات', "Gentlemen's Doubles": 'لزوجي الرجال',
    'Austrian Grand Prix': 'جائزة النمسا الكبرى',
    'British Grand Prix': 'جائزة بريطانيا الكبرى',
    'Abu Dhabi Grand Prix': 'جائزة أبوظبي الكبرى',
    'Belgian Grand Prix': 'جائزة بلجيكا الكبرى',
    'Italian Grand Prix': 'جائزة إيطاليا الكبرى',
    'Spanish Grand Prix': 'جائزة إسبانيا الكبرى',
    'Hungarian Grand Prix': 'جائزة المجر الكبرى',
    'Dutch Grand Prix': 'جائزة هولندا الكبرى',
    'Monaco Grand Prix': 'جائزة موناكو الكبرى',
    'Japanese Grand Prix': 'جائزة اليابان الكبرى',
    'Summer Games': 'الألعاب الصيفية',
    'Archery': 'الرماية بالقوس', 'Handball': 'كرة اليد',
    'Basketball': 'كرة السلة', 'Swimming': 'السباحة',
    'Athletics': 'ألعاب القوى', 'Tennis': 'التنس',
    'Rowing': 'التجديف', 'Fencing': 'المبارزة',
    'Gymnastics': 'الجمباز', 'Volleyball': 'الكرة الطائرة',
    'Golf': 'الغولف', 'Football': 'كرة القدم', 'Rugby Sevens': 'الرغبي السباعي',
    'Oasis concert': 'حفل أواسيس',
    'Euro 2028 Final Tickets': 'نهائي كأس أمم أوروبا 2028',
    'Derby County FC vs Sheffield United FC EFL Championship': 'ديربي كاونتي ضد شيفيلد يونايتد · دوري البطولة الإنجليزية',
    'Team 1 vs Team 2': 'الفريق 1 ضد الفريق 2',
    'August': 'أغسطس', 'September': 'سبتمبر',
}
SESSION_PATTERN = re.compile(r'(?<!\w)(?:' + '|'.join(re.escape(key) for key in SESSION_TERMS) + r')(?!\w)', re.I)
SESSION_LOOKUP = {key.casefold(): value for key, value in SESSION_TERMS.items()}


def normalize_arabic_event_name(source, title):
    if not re.search(r'[\u0600-\u06ff]', title):
        return title
    title = re.sub(r'(?<=\s)vs?\.?(?=\s)', 'ضد', title, flags=re.I)
    title = title.replace('3x3', '3×3').replace('أنجيه SCO', 'أنجيه')
    if re.search(r'\bLens\b', source, re.I):
        title = title.replace('عدسة', 'لانس')
    if re.search(r'\bNice\b', source, re.I):
        title = title.replace('لطيف', 'نيس')
    groups = dict(zip('ABCDEF', 'أبجدهو'))
    return re.sub(r'(المجموعة\s+)([A-F])\b', lambda m: m[1] + groups[m[2]], title)


def needs_event_translation(name):
    # Session codes identify the ticket product and retain their published spelling.
    return bool(LATIN.search(re.sub(r'\b[A-Z]{2,4}\d{2,3}\b', '', name)))


def arabic_event_name(name, name_map):
    source = name.replace('’', "'")
    known = normalize_arabic_event_name(name, localize_display_label(name, 'ar', name_map))
    if not LATIN.search(known):
        return known
    translated = normalize_arabic_event_name(name, SESSION_PATTERN.sub(lambda match: SESSION_LOOKUP[match[0].casefold()], source))
    return translated if translated != source and not needs_event_translation(translated) else known
