"""Public storefront settings, stored on the existing homepage CMS record."""
from cms.models import SitePage
from .homepage import PAGE_SLUG

DEFAULTS = {
    'brand_name': 'EPL World', 'logo': '/eplworld-logo.png',
    'tagline': 'Football tickets.',
    'footer_heading': 'Your next live experience starts here.',
    'footer_description': 'Find football tickets by club, competition or stadium.',
    'footer_note': 'Event dates and venues may change. Check the event details before making travel plans.',
    'seo_title': 'EPL World | Football tickets',
    'seo_description': 'Explore football fixtures, competitions, cities and venues with EPL World.',
    'help_label': 'Help', 'help_url': 'https://tickets.eplworld.com/en/faq',
    'cta_label': 'Find tickets', 'cta_url': '/en/advance-search',
    'hero_kicker': 'EPL World',
    'hero_intro': 'Search by club, stadium or city to find a date that fits your plans.',
    'search_placeholder': 'Search matches, clubs or cities',
    'catalog_note': 'Explore upcoming events on EPL World.',
    'football_image': '/stand-roar.webp',
    'music_image': '/stand-roar.webp',
    'sport_image': '/stand-roar.webp',
}
# On/off settings (kept apart from DEFAULTS, whose values are all text fields).
FLAG_DEFAULTS = {
    # Site-wide "hide from search engines": every storefront page says noindex, nofollow and
    # robots.txt disallows crawling.
    'noindex': False,
}
LINK_DEFAULTS = {
 'header': [('Matches','/en/advance-search'),('Clubs','/en/top-teams-tickets'),('Tournaments','/en/tournament-tickets')],
 'footer_explore': [('Matches','/en/advance-search'),('Clubs','/en/top-teams-tickets'),('Tournaments','/en/tournament-tickets'),('Blog','/en/blog')],
 'footer_competitions': [],
 'footer_clubs': [],
 'footer_venues': [],
 'footer_cities': [],
 'footer_support': [('Help centre','https://tickets.eplworld.com/en/faq'),('Contact us','https://tickets.eplworld.com/en/contact-us'),('About EPL World','https://tickets.eplworld.com/en/about-us')],
 'footer_legal': [('Terms and conditions','https://tickets.eplworld.com/en/terms-and-conditions'),('Privacy policy','https://tickets.eplworld.com/en/privacy-policy')],
}

def menu_defaults(key):
    if key in ('footer_venues', 'footer_cities'):
        from django.db.models import Case, When, Value, IntegerField
        from .models import GuideEntry

        group = key.removeprefix('footer_')
        rows = GuideEntry.objects.filter(kind=group)
        if group == 'venues':
            preferred = ('Old Trafford', 'Anfield', 'Emirates Stadium', 'Wembley Stadium',
                         'Allianz Arena', 'Etihad Stadium')
            rank = Case(*(When(name__iexact=name, then=Value(i)) for i, name in enumerate(preferred)),
                        default=Value(len(preferred)), output_field=IntegerField())
            rows = rows.order_by(rank, 'name', 'path')[:6]
        else:
            rows = rows.order_by('name', 'path')[:10]
        return [(name, '/en/' + path) for name, path in rows.values_list('name', 'path')]
    if key in ('footer_competitions','footer_clubs'):
        from .homepage import automatic_cards, SECTIONS
        group=key.removeprefix('footer_')
        return [(card['name'],'/en/'+card['path']) for card in automatic_cards(group,[],SECTIONS)[:6]]
    return LINK_DEFAULTS[key]


def site_content(*, layout=None):
    page = SitePage.objects.filter(slug=PAGE_SLUG).first()
    if page and layout is not None and page.extra.get('menu_layout'):
        layout['menu_layout'] = page.extra['menu_layout']
    saved = page.extra.get('storefront', {}) if page else {}
    result = {**DEFAULTS, **{key:value for key,value in saved.items() if key in DEFAULTS}}
    result.update({key: bool(saved.get(key, default)) for key, default in FLAG_DEFAULTS.items()})
    saved_sections = {section.key:section for section in page.sections.prefetch_related('items')} if page else {}
    menus = {}
    for key, defaults in LINK_DEFAULTS.items():
        section = saved_sections.get('epl-'+key)
        rows = [{'title':title,'href':href} for title,href in menu_defaults(key)]
        if section and section.extra.get('mode') == 'manual':
            selected = [{'title':item.title,'href':item.href} for item in section.items.all() if item.is_visible]
            # Retain the original six curated cities and extend older menus on publication.
            if key == 'footer_cities' and len(selected) == 6:
                names = {item['title'].strip().casefold() for item in selected}
                links = {item['href'] for item in selected}
                selected += [item for item in rows if item['title'].casefold() not in names
                             and item['href'] not in links][:4]
            rows = selected
        menus[key] = {'heading':section.heading if section else {'header':'Navigation','footer_explore':'Explore','footer_support':'Support','footer_legal':'Legal','footer_competitions':'Top competitions','footer_clubs':'Popular clubs','footer_cities':'Explore by city','footer_venues':'Popular venues'}[key],
            'visible':section.is_visible if section else True, 'items':rows}
    return {**result, 'menus':menus}
