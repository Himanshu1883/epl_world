from functools import lru_cache
import json

from bs4 import BeautifulSoup
from django.http import Http404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from cms.content.storefront_order_pages import order_pages
from cms.models import PageSection, SitePage
from cms.rich_text import sanitize_blog_html
from cms.content.company_pages import PACK_DIRECTORY


@lru_cache(maxsize=3)
def default_form(slug):
    packs = {'sell-your-tickets': 'sell-tickets', 'contact-us': 'contact-us', 'track-order': 'track-order'}
    if slug not in packs:
        return None
    pack = json.loads((PACK_DIRECTORY / (packs[slug] + '.json')).read_text(encoding='utf-8'))
    spec = next(s['extra'] for s in pack['sections'] if s.get('extra', {}).get('fields'))
    fields = []
    for field in spec['fields']:
        if field['name'] == 'seller_type':
            field = {**field, 'type': 'select', 'options': spec['seller_tabs']}
        elif field['name'] in ('city', 'country'):
            field = {**field, 'type': 'text', 'placeholder': ''}
        fields.append(field)
        if field['name'] == 'seller_type':
            fields.extend([
                {'name': 'company', 'label': 'Company name', 'type': 'text', 'business_only': True, 'required': True},
                {'name': 'website', 'label': 'Business website', 'type': 'url', 'business_only': True},
            ])
    titles = {'contact-us': 'Send an enquiry', 'sell-your-tickets': 'Seller application', 'track-order': 'Find your order'}
    return {'title': titles[slug], 'fields': fields}


@api_view(['GET'])
@permission_classes([AllowAny])
def company_content(request, slug):
    page = SitePage.objects.filter(slug='epl-company-' + slug, page_type=SitePage.TYPE_CONTENT).first()
    if page is not None:
        if not page.is_published:
            raise Http404
        visible = page.sections.filter(is_visible=True)
    elif slug in order_pages():
        # Use the same section and contents builder as an imported CMS page.
        defaults = order_pages()[slug]
        page = SitePage(title=defaults['title'], seo_description=defaults['seo_description'])
        visible = [PageSection(**section) for section in defaults['sections']]
    else:
        aliases = {'faq': 'faqs', 'about-us': 'about-us', 'contact-us': 'contact-us'}
        pack_slug = aliases.get(slug)
        if not pack_slug:
            raise Http404
        pack = json.loads((PACK_DIRECTORY / (pack_slug + '.json')).read_text(encoding='utf-8'))
        sections = [{key: section.get(key, '') for key in
                     ('key', 'heading', 'body', 'background_image_url', 'cta_label', 'cta_href')}
                    for section in pack['sections'] if not section.get('extra', {}).get('fields')]
        for section in sections:
            section['body'] = sanitize_blog_html(section['body'])
        return Response({'data': {'title': pack['title'], 'seo_title': pack.get('seo_title', ''),
                                 'description': pack.get('seo_description', ''), 'sections': sections,
                                 'contents': [], 'form': default_form(slug)}})
    arabic_legal = slug in ('legal-privacy-policy', 'terms-and-conditions') and request.query_params.get('locale') == 'ar'
    sections = []
    contents = []
    form = (page.extra or {}).get('form', default_form(slug))
    for section in visible:
        if form and section.key == 'action':
            continue
        html = section.body
        language = 'en'
        if arabic_legal and html:
            from cms.i18n import locale_block
            from cms.privacy_policy_ar import translate_privacy_body
            translated = locale_block(section.extra, 'ar').get('body')
            if not translated and slug == 'legal-privacy-policy':
                translated = translate_privacy_body(html)
            if translated:
                html, language = translated, 'ar'
        body = BeautifulSoup(sanitize_blog_html(html), 'html.parser')
        for link in body.select('a[href="/en/"], a[href="https://tickets.eplworld.com/en/"]'):
            link['href'] = '/en'
        if slug == 'sell-your-tickets':
            for text in body.find_all(string=lambda value: value and '1boxoffice' in value.casefold()):
                if 'payment' in text.casefold():
                    text.replace_with('Receive payment for your completed ticket sales.')
        if slug in ('terms-and-conditions', 'legal-privacy-policy', 'track-order'):
            for heading in body.select('h4,h5,h6'):
                heading.name = 'h3' if language != 'ar' and section.heading and section.key != 'hero' else 'h2'
        if section.key != 'hero' and section.heading:
            contents.append({'id': 'section-' + section.key, 'label': section.heading})
        # Keep the original tab targets while moving their index into the sidebar.
        for menu in body.select('ul'):
            anchors = menu.select('a[href^="#vtab"]')
            if anchors and len(anchors) == len(menu.select('li')):
                for anchor in anchors:
                    target = anchor['href'][1:]
                    if body.find(id=target):
                        contents.append({'id': target, 'label': anchor.get_text(' ', strip=True)})
                menu.decompose()
        for i, heading in enumerate(body.select('h2,h3,h4,h5,h6')):
            label = ' '.join(heading.stripped_strings).removeprefix('messages.')
            if language == 'ar' and label == 'سياسة الخصوصية':
                heading.decompose()
                continue
            if label.casefold() in {page.title.casefold(), 'terms & conditions', 'your details'}:
                heading.decompose()
                continue
            if label and not heading.find_parent(id=lambda value: value and value.startswith('vtab')):
                target = heading.get('id') or f'heading-{section.key}-{i}'
                heading['id'] = target
                contents.append({'id': target, 'label': label})
        if not body.get_text(strip=True) and not body.find('img'):
            body.clear()
        sections.append({
            'key': section.key, 'heading': section.heading, 'body': str(body), 'body_language': language,
            'background_image_url': section.background_image_url,
            'cta_label': section.cta_label, 'cta_href': section.cta_href,
        })
    return Response({'data': {'title': page.title, 'seo_title': page.seo_title,
                              'description': page.seo_description, 'sections': sections,
                              'contents': contents, 'form': form}})


@api_view(['GET'])
@permission_classes([AllowAny])
def epl_pages(request, lang):
    if lang not in ('ar', 'en'):
        raise Http404
    from api.services.public_read_cache import cached_public_response, public_read_key
    return cached_public_response(public_read_key(request, 'epl_pages'),
                                  lambda: _build_epl_pages(lang), fresh=30, stale=0, wait_seconds=1)


def _build_epl_pages(lang):
    prefix = f'epl-{lang}-'
    pages = SitePage.objects.filter(slug__startswith=prefix, is_published=True,
                                    page_type=SitePage.TYPE_CONTENT).prefetch_related('sections')
    return Response({page.slug[len(prefix):]: {
        'title': page.title, 'description': page.seo_description,
        'target':page.extra.get('target',''), 'image': page.seo_image_url, 'alias': page.extra.get('alias', ''),
        'link': page.extra.get('link', ''), 'action': page.extra.get('action', ''),
        'sections': [{'key': s.key, 'heading': s.heading, 'body': s.body,
                      'cta': s.cta_label, 'href': s.cta_href, 'image': s.background_image_url, 'limit': (s.extra or {}).get('limit')}
                     for s in sorted(page.sections.all(), key=lambda s: (s.sort_order, s.pk))
                     if s.is_visible],
    } for page in pages})


@api_view(['GET'])
@permission_classes([AllowAny])
def interface_copy(request):
    from cms.interface_copy import overrides
    return Response(overrides())
