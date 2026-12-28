"""Public storefront settings, stored on the existing homepage CMS record."""
from cms.models import SitePage
from .homepage import PAGE_SLUG

DEFAULTS = {
    'brand_name': 'TixTransfer', 'logo': 'https://listmyticket.s3.eu-west-2.amazonaws.com/backend-uploads/tixtransfer/cms/tixtransfer-9668b4fd.webp',
    'tagline': 'Football, concerts and live events.',
    'footer_heading': 'Your next live experience starts here.',
    'footer_description': 'Explore football fixtures, discover artists on tour, and plan your next event by city or venue.',
    'footer_note': 'Event dates and venues may change. Check the event details before making travel plans.',
    'seo_title': 'TixTransfer | Football, concerts and live events',
    'seo_description': 'Explore football fixtures, concert tours, competitions, cities and venues with TixTransfer.',
    'help_label': 'Help', 'help_url': 'https://www.tixtransfer.com/en/faq',
    'cta_label': 'Find tickets', 'cta_url': '/en/events',
    'hero_kicker': 'Football · Concerts · Live events',
    'hero_intro': 'Search by team, artist or city to find a date that fits your plans.',
    'search_placeholder': 'Search events, teams or artists',
    'catalog_note': 'Explore upcoming events on TixTransfer.',
    'football_image': 'https://listmyticket.s3.eu-west-2.amazonaws.com/backend-uploads/tixtransfer/cms/optimized-stadium-3-640-4d85a7fc.webp',
    'music_image': 'https://listmyticket.s3.eu-west-2.amazonaws.com/backend-uploads/tixtransfer/cms/artists-oasis-9bc673f9.webp',
    'sport_image': 'https://listmyticket.s3.eu-west-2.amazonaws.com/backend-uploads/tixtransfer/cms/optimized-stadium-3-640-4d85a7fc.webp',
}
# On/off settings (kept apart from DEFAULTS, whose values are all text fields).
FLAG_DEFAULTS = {
    # Site-wide "hide from search engines": every storefront page says noindex, nofollow and
    # robots.txt disallows crawling.
    'noindex': False,
}
LINK_DEFAULTS = {
 'header': [('Football tickets','/en/football-tickets'),('Concert tickets','/en/artists'),('Sports','/en/sports'),('Cities','/en/cities'),('Venues','/en/venues')],
 'footer_explore': [('Football tickets','/en/football-tickets'),('Concert tickets','/en/artists'),('All sports','/en/sports'),('Event calendar','/en/events'),('Cities','/en/cities'),('Venues','/en/venues'),('Blog','/en/blog')],
 'footer_competitions': [],
 'footer_clubs': [],
 'footer_venues': [],
 'footer_cities': [],
 'footer_support': [('Help centre','https://www.tixtransfer.com/en/faq'),('Contact us','https://www.tixtransfer.com/en/contact-us'),('About TixTransfer','https://www.tixtransfer.com/en/about-us')],
 'footer_legal': [('Terms and conditions','https://www.tixtransfer.com/en/terms-and-conditions'),('Privacy policy','https://www.tixtransfer.com/en/legal-privacy-policy')],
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
        section = saved_sections.get('tt-'+key)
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
