import json
import re
from pathlib import Path

from bs4 import BeautifulSoup, Comment
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cms.models import PageSection


class Command(BaseCommand):
    help = 'Validate and import an Arabic terms translation keyed by exact English passages.'

    def add_arguments(self, parser):
        parser.add_argument('translation_file', type=Path)
        parser.add_argument('--apply', action='store_true', help='Save the reviewed Arabic text to the CMS.')

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            translations = json.loads(options['translation_file'].read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise CommandError(str(exc)) from exc
        if not isinstance(translations, dict):
            raise CommandError('Expected an object keyed by English passages.')
        sections = list(PageSection.objects.select_for_update().filter(
            page__slug='epl-company-terms-and-conditions', page__is_published=True, is_visible=True).exclude(body=''))
        if not sections:
            raise CommandError('No published terms sections found.')
        missing = set()
        replacements = []
        for section in sections:
            soup = BeautifulSoup(section.body, 'html.parser')
            for node in soup.find_all(string=True):
                raw = str(node)
                source = ' '.join(raw.split())
                if not source or isinstance(node, Comment):
                    continue
                target = translations.get(source)
                if not isinstance(target, str) or not target.strip() or sorted(re.findall(r'[0-9]+', source)) != sorted(re.findall(r'[0-9]+', target)):
                    missing.add(source)
                    continue
                node.replace_with(raw[:len(raw)-len(raw.lstrip())] + target.strip() + raw[len(raw.rstrip()):])
            replacements.append((section, str(soup)))
        if missing:
            raise CommandError(f'{len(missing)} passages are missing or have changed numbers. First affected passage: {min(missing)[:180]}')
        for section, html in replacements:
            extra = section.extra or {}
            locales = extra.setdefault('i18n', {})
            arabic = locales.setdefault('ar', {})
            if not arabic.get('body') and options['apply']:
                arabic['body'] = html
                section.extra = extra
                section.save(update_fields=['extra'])
        self.stdout.write(f'Validated {len(sections)} sections. ' + ('Saved missing Arabic bodies.' if options['apply'] else 'Preview only.'))
