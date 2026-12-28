"""Add bilingual, editable guidance to every indexed tournament and club page."""
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from cms.models import SitePage, PageSection, LocaleString
from cms.i18n import CMS_PAGE_SECTION, fetch_catalog_name_map, localize_display_label
from cms.public_cache import batch_public_cache_invalidation
from storefront.models import GuideEntry
from storefront.jobs import defer_rebuilds, request_rebuild

COPY = {
    'competitions': [
        ('overview', 'Explore {name} tickets', 'Browse the listed {name} events and choose a fixture to see its ticket options. The event schedule and participating clubs on this page come from the current catalogue. Availability is specific to each match.',
         'استكشف تذاكر {name}', 'تصفح فعاليات {name} المدرجة واختر مباراة للاطلاع على خيارات التذاكر. يعتمد جدول الفعاليات والفرق المشاركة في هذه الصفحة على الكتالوج الحالي. يختلف توفر التذاكر من مباراة إلى أخرى.'),
        ('clubs', 'Clubs and fixtures in {name}', 'Use the club cards above to explore fixtures for the participating teams. Check both teams, the venue and the match date before choosing an event. A club may have fixtures in more than one competition.',
         'الفرق والمباريات في {name}', 'استخدم بطاقات الفرق أعلاه لاستكشاف مباريات الفرق المشاركة. تحقق من الفريقين والملعب وتاريخ المباراة قبل اختيار الفعالية. قد يشارك الفريق في أكثر من بطولة.'),
        ('tickets', 'Choosing tickets for {name}', 'Open a fixture to review the available listings, quantities and seating information. Read the delivery details and any restrictions on the selected listing before continuing. If no listings are available, use the ticket request form on the event page.',
         'اختيار تذاكر {name}', 'افتح صفحة المباراة لمراجعة العروض المتاحة والكميات ومعلومات المقاعد. اقرأ تفاصيل التسليم وأي قيود على العرض المختار قبل المتابعة. إذا لم تتوفر عروض، استخدم نموذج طلب التذاكر في صفحة الفعالية.'),
        ('visit', 'Planning your visit', 'Match dates, kick-off times and venues may change. Confirm the latest details before arranging travel, and check the venue’s entry rules and permitted items. Review the event location when booking transport and accommodation.',
         'التخطيط لزيارتك', 'قد تتغير تواريخ المباريات وأوقات الانطلاق والملاعب. تأكد من أحدث التفاصيل قبل ترتيب السفر، وراجع قواعد الدخول والأغراض المسموح بها في الملعب. تحقق من موقع الفعالية عند حجز وسائل النقل والإقامة.'),
    ],
    'clubs': [
        ('overview', '{name} tickets and fixtures', 'Explore the listed {name} fixtures and open a match to view its ticket options. Use the event details to distinguish home and away matches and identify the competition and venue.',
         'تذاكر ومباريات {name}', 'استكشف مباريات {name} المدرجة وافتح صفحة المباراة لعرض خيارات التذاكر. استخدم تفاصيل الفعالية للتمييز بين المباريات على أرض الفريق وخارجها، والتعرف على البطولة والملعب.'),
        ('schedule', 'Following the {name} schedule', 'Check the match date, start time and location for each fixture. Games in different competitions may take place at different venues. Dates and times can change, so confirm the schedule before making travel plans.',
         'متابعة جدول مباريات {name}', 'تحقق من تاريخ المباراة ووقت بدايتها وموقعها لكل فعالية. قد تقام مباريات البطولات المختلفة في ملاعب مختلفة. يمكن أن تتغير التواريخ والأوقات، لذا تأكد من الجدول قبل وضع خطط السفر.'),
        ('tickets', 'Choosing your {name} tickets', 'Select a fixture to compare the available ticket listings. Review the seating category, quantity, delivery method and listing restrictions before proceeding. When no tickets are listed, the event page provides a ticket request form.',
         'اختيار تذاكر {name}', 'اختر مباراة لمقارنة عروض التذاكر المتاحة. راجع فئة المقاعد والكمية وطريقة التسليم وقيود العرض قبل المتابعة. عندما لا توجد تذاكر مدرجة، توفر صفحة الفعالية نموذجاً لطلب التذاكر.'),
        ('visit', 'Before you travel', 'Check the stadium address and entry guidance for the selected match. Allow time for transport and entry checks, and review the delivery instructions for your tickets. Follow the venue’s rules for bags, identification and accompanying children.',
         'قبل السفر', 'تحقق من عنوان الملعب وإرشادات الدخول للمباراة المختارة. خصص وقتاً للمواصلات وإجراءات الدخول، وراجع تعليمات تسليم تذاكرك. اتبع قواعد الملعب المتعلقة بالحقائب وإثبات الهوية ومرافقة الأطفال.'),
    ],
}

class Command(BaseCommand):
    help = 'Seed English/Arabic tournament and club guidance without overwriting existing editor content.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        guides = list(GuideEntry.objects.filter(kind__in=COPY).order_by('path'))
        if not guides:
            self.stdout.write('No indexed tournaments or clubs. Build the storefront index first.')
            return
        if options['dry_run']:
            self.stdout.write(f'{len(guides)} indexed pages; up to {len(guides) * 4} bilingual sections. No changes written.')
            return
        names = fetch_catalog_name_map('ar')
        created = 0
        with batch_public_cache_invalidation(), defer_rebuilds(), transaction.atomic():
            for guide in guides:
                entity_kind = 'tournament' if guide.kind == 'competitions' else 'team'
                page = SitePage.objects.filter(page_type=SitePage.TYPE_ENTITY_DETAIL, extra__entity_kind=entity_kind).filter(
                    Q(extra__catalog_id=guide.source_id) | Q(extra__entity_id=guide.source_id)).first()
                if page is None:
                    import hashlib
                    page = SitePage.objects.create(slug='guide-'+hashlib.sha256(guide.path.encode()).hexdigest()[:24],
                        title=guide.name, page_type=SitePage.TYPE_ENTITY_DETAIL,
                        extra={'entity_kind':entity_kind, 'catalog_id':guide.source_id})
                # Imported articles and all existing administrator sections remain authoritative.
                ar_name = localize_display_label(guide.name, 'ar', names)
                for order, (key, heading, body, ar_heading, ar_body) in enumerate(COPY[guide.kind], 900):
                    section, added = PageSection.objects.get_or_create(page=page, key='editorial-'+key,
                        defaults={'heading':heading.format(name=guide.name), 'body':body.format(name=guide.name),
                                  'sort_order':order, 'extra':{'seed':'entity-editorial-v1'}})
                    created += added
                    for field, en, ar in [('heading', heading, ar_heading), ('body', body, ar_body)]:
                        for locale, value, name in [('en',en,guide.name), ('ar',ar,ar_name)]:
                            LocaleString.objects.get_or_create(object_type=CMS_PAGE_SECTION, object_id=str(section.pk),
                                field_name=field, locale=locale, defaults={'value':value.format(name=name)})
            request_rebuild()
        self.stdout.write(f'{"Dry run: " if options["dry_run"] else ""}{len(guides)} pages considered; {created} editorial sections added. Existing content preserved.')
