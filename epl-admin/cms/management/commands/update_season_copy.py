"""Persist the approved 2024-25 -> 2026-27 editorial copy correction.

Dry run by default. Does not change catalog fixtures, dates, identifiers, URLs,
HTML attributes, media filenames, or editorial revision history.
"""
import json
import re
from pathlib import Path

from django.apps import apps
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from storefront.jobs import defer_rebuilds

SEASON = re.compile(r'\b2024\s*[-–—/]\s*(?:2025|25)\b')
PROTECTED = re.compile(r'url|href|slug|path|date|filename|(^|_)id$', re.I)
FIELDS = {
    'SitePage': ('title', 'seo_title', 'seo_description', 'extra'),
    'PageSection': ('heading', 'subheading', 'body', 'cta_label', 'extra'),
    'SectionItem': ('title', 'subtitle', 'body', 'badge', 'extra'),
    'NavMenu': ('label', 'extra'),
    'NavItem': ('label', 'description', 'badge', 'extra'),
    'LocaleString': ('value',),
    'BlogPost': ('title', 'excerpt', 'content_html', 'seo_title', 'seo_description'),
    'CmsMediaAsset': ('title', 'title_ar', 'alt_text', 'alt_text_ar', 'caption', 'caption_ar'),
}


def replace_copy(value, key=''):
    if PROTECTED.search(key):
        return value
    if isinstance(value, str):
        # Preserve markup and embedded links, including text-form URLs.
        parts = re.split(r'(<[^>]*>|https?://[^\s<>"\']+|(?<!\w)/[^\s<>"\']+)', value)
        return ''.join(part if part.startswith(('<', 'http://', 'https://', '/'))
                       else SEASON.sub('2026-27', part) for part in parts)
    if isinstance(value, list):
        return [replace_copy(item, key) for item in value]
    if isinstance(value, dict):
        return {name: replace_copy(child, name) for name, child in value.items()}
    return value


class Command(BaseCommand):
    help = 'Update stored CMS season copy to 2026-27; preview unless --apply.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--backup', help='New JSON file for original changed field values (required with --apply).')

    def handle(self, *args, **options):
        if options['apply'] and not options['backup']:
            raise CommandError('--apply requires --backup /path/to/new-backup.json')
        changes = []
        with defer_rebuilds(), transaction.atomic():
            for name, fields in FIELDS.items():
                model = apps.get_model('cms', name)
                rows = model.objects.all()
                if options['apply']:
                    rows = rows.select_for_update()
                for row in rows.iterator():
                    before, after = {}, {}
                    for field in fields:
                        key = row.field_name if name == 'LocaleString' else field
                        old = getattr(row, field)
                        new = replace_copy(old, key)
                        if old != new:
                            before[field], after[field] = old, new
                    if after:
                        changes.append((row, before, after))
                        self.stdout.write(f'{name} {row.pk}: {", ".join(after)}')
            if options['apply']:
                backup = [{'model': row._meta.label, 'pk': str(row.pk), 'before': before, 'after': after}
                          for row, before, after in changes]
                try:
                    with Path(options['backup']).open('x', encoding='utf-8') as out:
                        json.dump(backup, out, ensure_ascii=False, indent=2)
                except OSError as exc:
                    raise CommandError(f'Cannot create backup: {exc}') from exc
                for row, _, after in changes:
                    for field, value in after.items():
                        setattr(row, field, value)
                    row.save(update_fields=[*after, 'updated_at'])
        self.stdout.write(f'{"Updated" if options["apply"] else "Would update"} {len(changes)} CMS records.')
