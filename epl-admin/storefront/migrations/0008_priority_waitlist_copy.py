from django.db import migrations


def add_priority_copy(apps, schema_editor):
    pages = apps.get_model('storefront', 'WaitlistContent').objects.using(schema_editor.connection.alias)
    copy = {
        '/en/italy-tickets': (
            'For an Italy national football team fixture, include the opponent and whether you want a home or away match. Italy plays home fixtures in different cities, so wait for the venue announcement before choosing accommodation.',
            'Can I request seats with Italy supporters at an away match?',
            'Mention the visiting supporters’ section in your enquiry. The host association sets the allocation and entry conditions for each fixture.',
        ),
        '/ar/italy-tickets': (
            'لطلب تذاكر منتخب إيطاليا لكرة القدم، اذكر اسم المنافس وحدد ما إذا كنت ترغب في حضور مباراة على أرض المنتخب أو خارجها. يستضيف المنتخب مبارياته في مدن مختلفة، لذا انتظر إعلان الملعب قبل اختيار مكان الإقامة.',
            'هل يمكنني طلب مقاعد مع مشجعي إيطاليا خارج أرضها؟',
            'اذكر في طلبك أنك تفضّل الجلوس في قسم الجمهور الزائر. يحدد الاتحاد المضيف عدد المقاعد وشروط الدخول لكل مباراة.',
        ),
        '/en/asia-cup-tickets': (
            'For Asia Cup cricket, tell us the teams or stage you want to see. If you are following a team through the tournament, include the cities and dates you can attend so each match can be checked separately.',
            'Can I enquire about a final before the finalists are known?',
            'Yes. Specify the final in your enquiry. If you only want to attend when a particular team qualifies, include that condition before requesting ticket options.',
        ),
        '/ar/asia-cup-tickets': (
            'لطلب تذاكر كأس آسيا للكريكيت، حدّد المنتخبين أو الدور الذي ترغب في حضوره. إذا كنت تتابع منتخباً طوال البطولة، اذكر المدن والتواريخ المناسبة لك حتى يتسنى التحقق من كل مباراة على حدة.',
            'هل يمكنني الاستفسار عن النهائي قبل معرفة المنتخبين المتأهلين؟',
            'نعم. حدّد المباراة النهائية في طلبك. وإذا كان حضورك مشروطاً بتأهل منتخب معيّن، فاذكر ذلك عند الاستفسار عن التذاكر.',
        ),
    }
    for path, (intro, question, answer) in copy.items():
        pages.get_or_create(path=path, defaults={
            'introduction': intro, 'faqs': [{'question': question, 'answer': answer}], 'published': True,
        })


class Migration(migrations.Migration):
    dependencies = [('storefront', '0007_waitlistcontent')]
    operations = [migrations.RunPython(add_priority_copy, migrations.RunPython.noop)]
