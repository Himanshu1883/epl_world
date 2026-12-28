from django.core.management.base import BaseCommand
from django.db import transaction
from cms.models import SitePage, PageSection

# The keys select renderers. All destination and fixture records come from the catalogue.
BLOCKS = [
    ('spotlight',6,('Match spotlight','مباريات مختارة'),('UK local time','بتوقيت الإمارات'),('View tickets','عرض التذاكر')),
    ('clubs',20,('Clubs','الأندية'),('',''),('','')),
    ('fixtures',6,('Upcoming matches','المباريات القادمة'),('',''),('View all','كل المباريات')),
    ('venues',3,('Popular venues','أبرز الملاعب'),('Explore stadiums with the most upcoming fixtures.','تعرّف على الملاعب التي تستضيف أكبر عدد من المباريات المقبلة.'),('View matches','عرض المباريات')),
    ('tournaments',8,('Tournaments','البطولات'),('',''),('All tournaments','جميع البطولات')),
    ('cities',8,('Popular cities','أبرز المدن'),('Plan a trip around your next match.','خطّط لرحلتك بحسب المدينة التي تستضيف مباراتك المقبلة.'),('','')),
    ('countries',6,('Explore by country','تصفّح حسب الدولة'),('Countries ranked by upcoming matches.','الدول مرتّبة بحسب عدد المباريات المقبلة.'),('','')),
    ('seller',1,('Have tickets to sell?','هل لديك تذاكر للبيع؟'),('Apply to list your football tickets on EPL World.','قدّم طلباً لعرض تذاكر مبارياتك على إي بي إل وورلد.'),('Become a seller','قدّم طلب البيع')),
]


class Command(BaseCommand):
    help = 'Add missing bilingual homepage sections without overwriting edits.'

    @transaction.atomic
    def handle(self, **options):
        for i,lang in enumerate(('en','ar')):
            page,_ = SitePage.objects.get_or_create(slug=f'epl-{lang}-homepage',defaults={
                'page_type':SitePage.TYPE_CONTENT,'title':('Football tickets','تذاكر المباريات')[i],
                'seo_description':('Explore match tickets by club, stadium and city.','تصفّح تذاكر المباريات حسب النادي والملعب والمدينة.')[i]})
            for pos,(key,limit,heading,body,cta) in enumerate(BLOCKS,1):
                page.sections.get_or_create(key=key,defaults={
                    'sort_order':pos*10,'heading':heading[i],'body':body[i],
                    'cta_label':cta[i],'extra':{'limit':limit}})
