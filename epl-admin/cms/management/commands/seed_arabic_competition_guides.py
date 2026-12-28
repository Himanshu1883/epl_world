"""Seed native Arabic guide copy for exact published competition pages."""
import json

from django.core.management.base import BaseCommand
from django.db import transaction

from cms.bilingual import EXTRA_TRANSLATION, decode_extra, path_key
from cms.i18n import CMS_PAGE_SECTION
from cms.models import LocaleString, PageSection
from cms.arabic_competition_guides import arabic_competition_guides


class Command(BaseCommand):
    help = 'Preview or seed Arabic reference articles for the named competition pages.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    @transaction.atomic
    def handle(self, *args, **options):
        guides = arabic_competition_guides()
        sections = {s.page.slug: s for s in PageSection.objects.select_related('page').filter(
            page__slug__in=guides, page__is_published=True, key='reference-article')}
        for slug, html in guides.items():
            section = sections.get(slug)
            if section is None:
                self.stdout.write(f'{slug}: no reference article record')
                continue
            identity = dict(object_type=CMS_PAGE_SECTION, object_id=str(section.pk),
                            field_name=EXTRA_TRANSLATION, locale='ar')
            existing = LocaleString.objects.select_for_update().filter(**identity).first()
            values = decode_extra(existing.value if existing else None)
            key = path_key(('body_html',))
            if values.get(key):
                self.stdout.write(f'{slug}: existing translation kept')
                continue
            values[key] = html
            if options['apply']:
                LocaleString.objects.update_or_create(**identity, defaults={'value': json.dumps(values, ensure_ascii=False)})
            self.stdout.write(f'{slug}: ' + ('seeded' if options['apply'] else 'ready'))
