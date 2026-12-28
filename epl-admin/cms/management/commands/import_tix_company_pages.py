"""Import the public English company pages once, preserving subsequent CMS edits."""
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cms.content.storefront_order_pages import order_pages
from cms.models import SitePage
from cms.rich_text import sanitize_blog_html


BASE = 'https://www.tixtransfer.com/en/'
HERO_IMAGE = 'https://listmyticket.s3.eu-west-2.amazonaws.com/backend-uploads/tixtransfer/cms/hero-crowd-tiers-d13a6082.webp'
PAGES = {
    'faq': 'Help centre', 'about-us': 'About TixTransfer', 'contact-us': 'Contact us',
    'terms-and-conditions': 'Terms and conditions', 'legal-privacy-policy': 'Privacy policy',
    'sell-your-tickets': 'Sell tickets', 'track-order': 'Track order',
}
ACTIONS = {'contact-us': 'Open contact form', 'track-order': 'Check order status',
           'sell-your-tickets': 'Open seller application'}


def fetch_page(slug):
    url = BASE + slug
    response = requests.get(url, timeout=20)
    response.raise_for_status()
    soup = BeautifulSoup(response.content, 'html.parser')
    if not soup.select_one('.onebox-header-area'):
        raise CommandError(f'Unexpected source page for {slug}')
    blocks = []
    for section in soup.select('section.section_50'):
        for tag in section.select('form, script, style, .modal, iframe'):
            tag.decompose()
        for link in section.select('a[href]'):
            href = link['href']
            if not href.startswith('#'):
                absolute = urljoin(url, href)
                link['href'] = absolute.replace(BASE, '/en/', 1) if absolute.removeprefix(BASE) in PAGES else absolute
        for img in section.select('img[src]'):
            img['src'] = urljoin(url, img['src'])
        for heading in section.select('h1'):
            heading.name = 'h2'
        if section.get_text(strip=True):
            blocks.append(sanitize_blog_html(str(section)))
    if not blocks and slug != 'faq':
        raise CommandError(f'Missing source content for {slug}')
    description = soup.select_one('meta[name="description"]')
    return blocks, description.get('content', '') if description else ''


class Command(BaseCommand):
    help = __doc__

    def add_arguments(self, parser):
        scope = parser.add_mutually_exclusive_group()
        scope.add_argument('--legal-only', action='store_true', help='Import only missing terms and privacy pages.')
        scope.add_argument('--orders-only', action='store_true', help='Import only missing Track order and Sell tickets pages from bundled content.')

    def handle(self, *args, **options):
        for slug, title in PAGES.items():
            if options.get('orders_only') and slug not in order_pages():
                continue
            if options.get('legal_only') and slug not in ('terms-and-conditions', 'legal-privacy-policy'):
                continue
            cms_slug = 'tix-' + slug
            if SitePage.objects.filter(slug=cms_slug).exists():
                if options.get('orders_only'):
                    self.stdout.write(f'Preserved existing {cms_slug}')
                continue
            if slug in order_pages():
                seed = order_pages()[slug]
                with transaction.atomic():
                    page, created = SitePage.objects.get_or_create(slug=cms_slug, defaults={
                        'page_type': SitePage.TYPE_CONTENT, 'title': seed['title'],
                        'seo_description': seed['seo_description'], 'is_published': True,
                        'extra': {'source_url': BASE + slug},
                    })
                    if created:
                        for section in seed['sections']:
                            page.sections.create(**section)
                        self.stdout.write(f'Imported {slug}')
                continue
            blocks, description = fetch_page(slug)
            with transaction.atomic():
                page, created = SitePage.objects.get_or_create(slug=cms_slug, defaults={
                    'page_type': SitePage.TYPE_CONTENT, 'title': title,
                    'seo_description': description, 'extra': {'source_url': BASE + slug},
                })
                if not created:
                    continue
                page.sections.create(key='hero', heading=title, background_image_url=HERO_IMAGE)
                for i, block in enumerate(blocks, start=1):
                    page.sections.create(key=f'content-{i}', body=block, sort_order=i)
                if slug in ACTIONS or slug == 'faq':
                    page.sections.create(key='action', sort_order=len(blocks) + 1,
                                         cta_label=ACTIONS.get(slug, 'Contact support'),
                                         cta_href=BASE + slug if slug in ACTIONS else '/en/contact-us')
            self.stdout.write(f'Imported {slug}')
