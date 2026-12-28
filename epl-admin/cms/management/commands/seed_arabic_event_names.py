from django.core.management.base import BaseCommand

from api.models import Event
from cms.arabic_event_names import arabic_event_name, needs_event_translation, normalize_arabic_event_name
from cms.i18n import fetch_catalog_name_map
from cms.models import LocaleString


class Command(BaseCommand):
    help = 'Preview or seed Arabic event display names from bundled and catalogue translations.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        identity = {'object_type': 'api.event', 'field_name': 'match_name', 'locale': 'ar'}
        existing = {row.object_id: row for row in LocaleString.objects.filter(**identity)}
        labels = fetch_catalog_name_map('ar')
        seeds = []
        repairs = []
        unresolved = 0
        for pk, source in Event.objects.exclude(match_name='').values_list('pk', 'match_name').iterator():
            if str(pk) in existing:
                row = existing[str(pk)]
                title = normalize_arabic_event_name(source, row.value)
                if title != row.value and not needs_event_translation(title):
                    repairs.append((row.pk, row.value, title))
                unresolved += needs_event_translation(title)
                continue
            title = arabic_event_name(source, labels)
            if needs_event_translation(title):
                unresolved += 1
            elif title != source:
                seeds.append(LocaleString(object_id=str(pk), value=title, **identity))
        if options['apply']:
            for pk, previous, title in repairs:
                LocaleString.objects.filter(pk=pk, value=previous).update(value=title)
            LocaleString.objects.bulk_create(seeds, batch_size=250, ignore_conflicts=True)
        self.stdout.write(f'{len(seeds)} seed candidates; {len(repairs)} existing title repairs; {unresolved} event names still contain Latin letters.')
