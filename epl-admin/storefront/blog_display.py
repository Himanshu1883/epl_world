"""Adapt older imported articles to the current CMS author and accordion format."""
import gzip
import json
import re
from functools import lru_cache
from pathlib import Path

from bs4 import BeautifulSoup

from cms.rich_text import sanitize_blog_html


@lru_cache(maxsize=1)
def _archived_faqs():
    # Only needed for legacy imports containing empty answer lists.
    source = Path(__file__).resolve().parents[1] / 'cms/seed_data/blog_launch_source.json.gz'
    try:
        with gzip.open(source, 'rt', encoding='utf-8') as stream:
            rows = json.load(stream)['posts']
    except (OSError, ValueError, KeyError):
        return {}
    result = {}
    for row in rows:
        for locale in ('en', 'ar'):
            post = row.get(locale) or {}
            groups = re.findall(r'<div class="blog-faq">.*?</div>', post.get('content_html') or '', re.S)
            if groups:
                result[post.get('title')] = ''.join(groups)
    return result


def _question(tag):
    return re.sub(r'^\d+[.)]\s*', '', tag.get_text(' ', strip=True))


def _accordions(soup, title):
    for heading in soup.find_all('h2'):
        if not re.fullmatch(r'(faqs?|frequently asked questions|الأسئلة الشائعة)[:؟]?', heading.get_text(strip=True), re.I):
            continue
        question = heading.find_next_sibling()
        group = soup.new_tag('div', attrs={'class': 'blog-faq'})
        answers = None
        while question and question.name == 'h3':
            answer = question.find_next_sibling()
            if not answer or answer.name not in ('p', 'ul', 'ol'):
                break
            following = answer.find_next_sibling()
            if answer.get_text(strip=True):
                item = soup.new_tag('details')
                summary = soup.new_tag('summary')
                summary.string = _question(question)
                item.append(summary)
                item.append(answer.extract())
            else:
                if answers is None:
                    archive = BeautifulSoup(_archived_faqs().get(title, ''), 'html.parser')
                    answers = {_question(s): s.parent for s in archive.select('details > summary')}
                item = answers.get(_question(question))
                if item is None:
                    break
                answer.decompose()
            question.decompose()
            group.append(item)
            question = following
        if group.contents:
            heading.insert_after(group)


def _steps(soup):
    """Recover flattened Step1 / title / description blocks from older editors."""
    for marker in list(soup.find_all('p', recursive=False)):
        if not marker.parent:
            continue
        match = re.fullmatch(r'(?:step|الخطوة)\s*(\d{1,2})[.:]?', marker.get_text(strip=True), re.I)
        if not match:
            continue
        title = marker.find_next_sibling()
        blanks = []
        while title and title.name == 'p' and not title.get_text(strip=True) and not title.find('img'):
            blanks.append(title)
            title = title.find_next_sibling()
        if not title or title.name != 'p' or not title.find('strong'):
            continue
        description = title.find_next_sibling()
        if not description or description.name != 'p' or not description.get_text(strip=True):
            continue
        group = marker.find_previous_sibling()
        number = int(match[1])
        if number == 1:
            group = soup.new_tag('ol', attrs={'class': 'blog-steps'})
            marker.insert_before(group)
        elif not group or 'blog-steps' not in group.get('class', []) or len(group.find_all('li', recursive=False)) != number - 1:
            continue
        item = soup.new_tag('li')
        group.append(item)
        for child in list(title.contents):
            item.append(child.extract())
        item.append(description.extract())
        for tag in [marker, *blanks, title]:
            tag.decompose()


def prepare_article(data):
    soup = BeautifulSoup(sanitize_blog_html(data['content_html']), 'html.parser')
    _steps(soup)
    for paragraph in soup.find_all('p', recursive=False):
        if re.match(r'^(?:Sources|المصادر)\s*:', paragraph.get_text(strip=True), re.I):
            paragraph['class'] = ['blog-sources']
        elif paragraph.find('a') and re.match(r'^(?:Buy|Book|Get|احجز|اشتر)\s', paragraph.get_text(strip=True), re.I):
            if paragraph.get_text(strip=True) == paragraph.a.get_text(strip=True):
                paragraph['class'] = ['blog-cta']
    _accordions(soup, data['title'])
    for marker in soup.find_all('p'):
        if marker.get_text(strip=True).casefold() not in ('written by', 'بقلم', 'كتب بواسطة'):
            continue
        name = marker.find_next_sibling()
        if not name or name.name != 'p' or not name.find('strong'):
            continue
        author = name.get_text(strip=True)
        if not author or (data.get('author') and data['author'] != author):
            continue
        data['author'] = author
        link = name.find('a', href=True)
        if link and link['href'].startswith('https://'):
            data['author_url'] = link['href']
        initials = marker.find_previous_sibling()
        if initials and initials.name == 'p' and initials.get_text(strip=True) == ''.join(w[0] for w in author.split()):
            initials.decompose()
        bio = name.find_next_sibling()
        if bio and bio.name == 'p' and not bio.find_next_sibling() and not bio.find('img'):
            data['author_bio'] = data.get('author_bio') or bio.get_text(' ', strip=True)
            bio.decompose()
        marker.decompose()
        name.decompose()
        break
    data['content_html'] = sanitize_blog_html(str(soup))
