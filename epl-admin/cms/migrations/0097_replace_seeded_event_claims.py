"""Rewrite seeded event-page copy that made claims this storefront doesn't make (another brand's
150% guarantee, a required account). Only exact seeded text is changed; edited copy is left alone."""
from django.db import migrations

ABOUT_SENTENCE = ' Every order on 1BoxOffice includes the 150% money-back guarantee.'
ITEMS = [
    # (old title, old body) -> (new title, new body)
    (('Sign in or register', 'An account is required to checkout and receive tickets.'),
     ('Enter your details', 'Add your contact details at checkout. No account is needed.')),
    (('Sign in or register', 'Create an account to complete checkout.'),
     ('Enter your details', 'Add your contact details at checkout. No account is needed.')),
    (('Complete secure payment', 'Your order is protected by the 150% guarantee.'),
     ('Complete secure payment', 'Pay securely by card. Your tickets are held while you check out.')),
    (('Complete payment', 'Your order is protected by the 150% guarantee.'),
     ('Complete payment', 'Pay securely by card. Your tickets are held while you check out.')),
    (('Are these tickets guaranteed?', 'Yes — every order includes the 150% money-back guarantee.'),
     ('How do I pay?', 'Card payments are taken securely by Stripe at checkout.')),
]


def forwards(apps, schema_editor):
    PageSection = apps.get_model('cms', 'PageSection')
    SectionItem = apps.get_model('cms', 'SectionItem')
    for section in PageSection.objects.filter(key='about', body__contains=ABOUT_SENTENCE.strip()).only('id', 'body'):
        PageSection.objects.filter(pk=section.pk).update(body=section.body.replace(ABOUT_SENTENCE, '').replace(ABOUT_SENTENCE.strip(), '').strip())
    for (old_title, old_body), (new_title, new_body) in ITEMS:
        SectionItem.objects.filter(title=old_title, body=old_body).update(title=new_title, body=new_body)


class Migration(migrations.Migration):
    dependencies = [('cms', '0096_siteconfiguration_analytics_settings')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
