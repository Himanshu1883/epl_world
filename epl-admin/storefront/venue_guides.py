"""Read venue-specific editorial and supplier data, keyed by catalog identity."""
import json
from functools import lru_cache
from pathlib import Path
from collections import Counter

from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from api.models import Venue
from cms.venue_references import gallery_packs as _gallery_packs, read_pack
from cms.event_seo import venue_schema_facts
from cms.catalog.catalog_entity_bg import venue_bg_image
from cms.models import PageSection, SitePage
from cms.supplier_media import hosted_supplier_image
from cms.venue_seat_map import build_seat_map
from .models import GuideEntry
from .venue_copy import AR_FACT_LABELS, correct_identity, venue_copy, refresh_venue_copy, _fact_rows
from django.utils.text import slugify

CONTENT = Path(__file__).resolve().parents[1] / 'cms' / 'content'


@lru_cache(maxsize=1)
def editorial_packs():
    packs = json.loads((CONTENT / 'venue_storefront_pages.json').read_text(encoding='utf8'))
    map_uses = Counter(p.get('map_image') for p in packs.values())
    return {str(p['row']['id']): p for p in packs.values() if p.get('row', {}).get('id')}, map_uses


def venue_menu_backgrounds(ids):
    """Resolve photos by catalog ID without fetching seating plans or building each guide."""
    def photo(value):
        url = hosted_supplier_image(value or '')
        path = url.partition('?')[0].partition('#')[0].lower()
        return url if path and not path.endswith(('/', '.svg')) else ''

    venues = Venue.objects.filter(pk__in=ids).only('pk', 'bg_image')
    images = {str(v.pk): photo(venue_bg_image(v)) for v in venues}
    missing = {pk for pk, url in images.items() if not url}
    if not missing:
        return images

    # Only read the first photo URL from each published guide's JSON.
    galleries = PageSection.objects.filter(
        page__is_published=True, page__extra__entity_kind='venue', page__extra__venue_view='detail',
        page__extra__catalog_id__in=sorted(missing), key='venue-guide-en',
    ).values_list('page__extra__catalog_id', 'is_visible', 'extra__guide__gallery__0__url')
    for pk, visible, url in galleries:
        if pk in missing:
            images[pk] = photo(url) if visible else ''
            missing.remove(pk)

    # Before a guide is imported, use the same S3 gallery and hero as the venue page.
    if not missing:
        return images
    for pack in _gallery_packs():
        for pk in tuple(missing):
            for item in pack.get(pk, {}).get('gallery', []):
                if url := photo(item.get('url')):
                    images[pk] = url
                    missing.remove(pk)
                    break
        if not missing:
            return images
    if missing:
        packs, _ = editorial_packs()
        for pk in missing:
            images[pk] = photo(packs.get(pk, {}).get('hero_image'))
    return images


def section_group(key):
    for group, fragments in {
        'facts': ('at-a-glance', 'facts', 'statistics'),
        'seating': ('seating-guide', 'stands'),
        'hospitality': ('hospitality', 'premium'),
        'facilities': ('accessibility', 'food-drink', 'facilities', 'bag-policy'),
        'travel': ('how-to-get', 'parking', 'getting-there'),
        'history': ('history', 'highlights'),
        'faq': ('faqs',),
    }.items():
        if any(fragment in key for fragment in fragments):
            return group
    return ''


@api_view(['GET'])
@permission_classes([AllowAny])
def venue_guide(request, slug):
    guide = get_object_or_404(GuideEntry, pk='venues/' + slug, kind='venues')
    venue = get_object_or_404(Venue, pk=guide.source_id)
    return Response({'data': build_venue_guide(venue, request.query_params.get('locale', 'en'))})


def build_venue_guide(venue, locale="en"):
    """Prefer the editable database guide; files remain a pre-import fallback."""
    from copy import deepcopy
    locale = 'ar' if locale == 'ar' else 'en'
    page = SitePage.objects.filter(is_published=True, extra__entity_kind='venue',
                                  extra__catalog_id=str(venue.pk), extra__venue_view='detail').first()
    section = page.sections.filter(key='venue-guide-' + locale).first() if page else None
    if section and isinstance(section.extra.get('guide'), dict):
        data = deepcopy(section.extra['guide'])
        data['name'] = venue.name
        data['summary'] = section.body
        if not section.is_visible:
            data.update(summary='', sections={}, gallery=[], facts=[])
            return data
        slug = page.extra.get('venue_slug') or slugify(venue.name)
        return refresh_venue_copy(data, venue, slug, locale, section.extra.get('seed_source'))
    return build_venue_guide_from_files(venue, locale)


def build_venue_guide_from_files(venue, locale="en"):
    """Import source for the database seed, also used before a venue is seeded."""
    reference, extra, article = [pack.get(str(venue.pk), {}) for pack in _gallery_packs()]
    packs, map_uses = editorial_packs()
    pack = packs.get(str(venue.pk), {})
    page = SitePage.objects.filter(is_published=True, extra__entity_kind='venue',
                                   extra__catalog_id=str(venue.pk), extra__venue_view='detail').first()
    sections = (pack.get('detail') or {}).get('source_sections', [])
    map_section = None
    if page:
        sections = []
        for section in page.sections.filter(is_visible=True):
            if section.key == 'seating-map':
                map_section = section
            sections.append({'key': section.key, 'heading': section.heading,
                             'blocks': section.extra.get('blocks') or [{'type': 'paragraph', 'text': section.body}]})
    groups = {}
    for section in sections:
        group = section_group(section['key'])
        if group and section.get('blocks'):
            groups.setdefault(group, []).append({'title': section.get('heading'), 'blocks': section['blocks']})
    facts = venue_schema_facts(venue)
    address = facts.get('address', {})
    location = ', '.join(dict.fromkeys(address[k] for k in
                         ('streetAddress','addressLocality','addressRegion','postalCode','addressCountry') if address.get(k)))
    coordinates = reference.get('coordinates') or article.get('coordinates') or next(iter(extra.get('coordinates', [])), None)
    if not coordinates and facts.get('geo'):
        coordinates = [facts['geo']['latitude'], facts['geo']['longitude']]
    photos = {p['url']: p for p in reference.get('gallery', []) + extra.get('gallery', []) + article.get('gallery', [])}
    seat_map = build_seat_map(venue, map_section)
    imported_map = pack.get('map_image', '')
    if not seat_map['svg_url'] and imported_map.startswith('https://listmyticket.s3.') and map_uses[imported_map] == 1:
        seat_map['svg_url'] = imported_map
    data = {'name': venue.name, 'address': location, 'coordinates': coordinates,
            'capacity': venue.capacity, 'gallery': list(photos.values()), 'sections': groups, 'map': seat_map}
    if venue.pk == 'bffc98347ee35b3ead06728d6f073c68':
        adelaide = json.loads((CONTENT / 'adelaide_oval_guide.json').read_text(encoding='utf8'))
        data.update({k: v for k, v in adelaide.items() if k in ('address', 'capacity', 'coordinates', 'gallery')})
        groups.update(adelaide['sections'])
        data['gallery'] += [p for p in photos.values() if p['url'] not in {img['url'] for img in data['gallery']}]
    if not data['gallery']:
        image = venue.bg_image or pack.get('hero_image', '')
        if image.startswith('https://listmyticket.s3.') and not image.lower().endswith('.svg'):
            data['gallery'].append({'url': image, 'caption': venue.name})
    rows = {}
    for section in groups.get('facts', []):
        for block in section['blocks']:
            for row in block.get('rows', [])[1:]:
                if len(row) == 2 and all(isinstance(v, str) and v.strip() for v in row):
                    rows[row[0]] = row[1]
    for key, value in extra.get('facts', []):
        rows.setdefault(key, value)
    if data['capacity'] and 'Capacity' not in rows:
        rows['Capacity'] = f"{data['capacity']:,}"
    slug = pack.get('row', {}).get('slug') or slugify(venue.name)
    data['facts'] = [[AR_FACT_LABELS.get(k.lower(), k) if locale == 'ar' else k, v] for k, v in rows.items()]
    correct_identity(data, slug, locale)
    data['summary'], data['sections'] = venue_copy(venue, slug, _fact_rows(data), seat_map, locale)
    return data
