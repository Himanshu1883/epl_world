from pathlib import Path
from django.core.management.base import BaseCommand
from django.db import transaction
from cms.models import SitePage, PageSection


class Command(BaseCommand):
    help = 'Create missing EPL World pages without replacing editorial changes.'

    @transaction.atomic
    def handle(self, **options):
        source = Path(__file__).resolve().parents[2] / 'content' / 'epl_pages.txt'
        count = 0
        for block in source.read_text().strip().split('@')[1:]:
            head, *rows = block.strip().splitlines()
            slug, *values = head.split('|')
            for i, lang in enumerate(('en', 'ar')):
                page, created = SitePage.objects.get_or_create(
                    slug=f'epl-{lang}-{slug}', defaults=dict(
                        title=values[i], seo_description=values[2+i],
                        page_type=SitePage.TYPE_CONTENT, is_published=True))
                if not created and slug != 'about-us':
                    continue
                count += int(created)
                for n, row in enumerate(rows, 1):
                    fields = row.split('|')
                    if not created and (n <= 3 or page.sections.filter(key=f'section-{n}').exists()):
                        continue
                    PageSection.objects.create(
                        page=page, key=f'section-{n}', heading=fields[i],
                        body=fields[i+2], sort_order=n*10, is_visible=True)
        self.stdout.write(f'Created {count} pages')
