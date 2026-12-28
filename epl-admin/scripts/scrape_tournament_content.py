"""Download public TixTransfer tournament editorial content; never connects to a database.

Run: python scripts/scrape_tournament_content.py [--slugs serie-a-tickets ...]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cms.rich_text import sanitize_blog_html

BASE = 'https://www.tixtransfer.com'
OUTPUT = Path(__file__).resolve().parents[1] / 'cms/content/tixtransfer_tournaments.json'


def extract(html: str, url: str, locale: str) -> dict:
    soup = BeautifulSoup(html, 'html.parser')
    title = soup.find('h1')
    if not title:
        raise ValueError('No tournament heading')
    wrappers = [node for node in soup.select('.fc_tickets, .accordion-wrapper')
                if not node.find_parent(class_='other_tournaments')]
    wrappers = [node for node in wrappers if not any(parent in wrappers for parent in node.parents)]
    article = BeautifulSoup(''.join(str(node) for node in wrappers), 'html.parser')
    for node in article.select('script, style, iframe, form, input, button, noscript'):
        node.decompose()
    for a in article.select('a[href]'):
        target = urlsplit(urljoin(url, a['href']))
        if target.hostname in ('www.tixtransfer.com', 'tixtransfer.com'):
            path = re.sub(r'^/(en|ar)(?=/|$)', '', target.path)
            a['href'] = '/' + locale + path + (('?' + target.query) if target.query else '')
        else:
            a['href'] = target.geturl()
    for img in article.select('img[src]'):
        img['src'] = urljoin(url, img['src'])
    content = sanitize_blog_html(str(article))
    plain = article.get_text(' ', strip=True)
    article_available = len(plain) >= 80 and (locale != 'ar' or bool(re.search(r'[\u0600-\u06ff]', plain)))
    teams = []
    for card in soup.select('.league_category .category_list'):
        link = card.find('a', href=lambda href: href and href.strip())
        image = card.find('img')
        name = card.get_text(' ', strip=True) or (image.get('alt', '') if image else '')
        if link and name:
            path = re.sub(r'^/(en|ar)/', '', urlsplit(urljoin(url, link['href'])).path)
            teams.append({'name': name, 'slug': path, 'href': f'/{locale}/{path}',
                          'image': urljoin(url, image['src']) if image and image.get('src') else ''})
    description = soup.find('meta', attrs={'name': 'description'})
    return {'title': title.get_text(' ', strip=True),
            'seo_title': soup.title.get_text(' ', strip=True) if soup.title else title.get_text(' ', strip=True),
            'seo_description': description.get('content', '') if description else '',
            'html': content if article_available else '', 'text': plain if article_available else '',
            'article_available': article_available, 'teams': teams, 'source_url': url,
            'sha256': hashlib.sha256(content.encode()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--slugs', nargs='+')
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    session = requests.Session()
    session.headers['User-Agent'] = 'TixTransfer-content-migration/1.0'
    seed = {'version': 1, 'scraped_at': datetime.now(timezone.utc).isoformat(), 'tournaments': [], 'failures': []}
    slugs = set(args.slugs or [])
    if not slugs:
        # Sports navigation supplies tournament links; related tournaments include
        # competitions which currently have no fixtures and are absent from the menu.
        for locale in ('en', 'ar'):
            response = session.get(f'{BASE}/{locale}/champions-league-tickets', timeout=25)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            nav = soup.select_one('ul.nav.navbar-nav > li.dropdown')
            links = nav.select('li.dropdown-submenu.sub > ul.dropdown-menu > li > a[href]') if nav else []
            links += soup.select('.other_tournaments a[href]')
            for link in links:
                parts = urlsplit(urljoin(BASE, link['href']))
                path = parts.path.strip('/').split('/')
                if parts.hostname in ('www.tixtransfer.com', 'tixtransfer.com') and len(path) == 2 and path[0] in ('en', 'ar'):
                    slugs.add(path[1])
    if not slugs:
        raise SystemExit('No tournament URLs discovered; refusing an empty export')
    seed['discovered_slugs'] = sorted(slugs)
    for index, slug in enumerate(sorted(slugs), 1):
        record = {'slug': slug, 'locales': {}}
        for locale in ('en', 'ar'):
            url = f'{BASE}/{locale}/{slug}'
            try:
                response = session.get(url, timeout=20)
                response.raise_for_status()
                if urlsplit(response.url).path.rstrip('/') != urlsplit(url).path:
                    raise ValueError('Source redirects to a different page')
                record['locales'][locale] = extract(response.text, url, locale)
                if not record['locales'][locale]['article_available']:
                    seed['failures'].append({'slug': slug, 'locale': locale, 'reason': 'No editorial article in this language; title, metadata and teams captured'})
            except (requests.RequestException, ValueError) as exc:
                seed['failures'].append({'slug': slug, 'locale': locale, 'reason': type(exc).__name__ + ': ' + str(exc)[:180]})
            time.sleep(0.15)
        if record['locales']:
            seed['tournaments'].append(record)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(seed, ensure_ascii=False, indent=2) + '\n')
        print(f'{index}/{len(slugs)} {slug}: {",".join(record["locales"]) or "no article"}', flush=True)
    print(f'Saved {len(seed["tournaments"])} tournaments; {len(seed["failures"])} locale gaps to {args.output}')


if __name__ == '__main__':
    main()
