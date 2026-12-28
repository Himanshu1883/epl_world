"""Install the business-provided Trustpilot embeds as editable CMS configuration."""
from django.db import migrations

CONFIG = {'enabled': True, 'header': 'header_1', 'widgets': {'header_1': {'name': 'Pop-Up', 'source': 'https://trstp.lt/QQCPir9XAg', 'attributes': {'class': 'trustpilot-widget', 'data-locale': 'en-US', 'data-template-id': '5418015fb0d04a0c9cf721f2', 'data-businessunit-id': '5a83f9a5313a1a00014ccc43', 'data-style-height': '30px', 'data-style-width': '100%', 'data-theme': 'dark', 'data-token': '', 'data-stars': '4,5', 'data-review-languages': 'en'}}, 'header_2': {'name': 'Micro Combo', 'source': 'https://trstp.lt/XakxR2ppBK', 'attributes': {'class': 'trustpilot-widget', 'data-locale': 'en-US', 'data-template-id': '5419b6ffb0d04a076446a9af', 'data-businessunit-id': '5a83f9a5313a1a00014ccc43', 'data-style-height': '20px', 'data-style-width': '100%', 'data-token': ''}}, 'header_3': {'name': 'Review Collector', 'source': 'https://trstp.lt/EnooRRXacP', 'attributes': {'class': 'trustpilot-widget', 'data-locale': 'en-US', 'data-template-id': '56278e9abfbbba0bdcd568bc', 'data-businessunit-id': '5a83f9a5313a1a00014ccc43', 'data-style-height': '52px', 'data-style-width': '100%', 'data-token': ''}}, 'home_banner': {'name': 'Micro Star', 'source': 'https://trstp.lt/ktMZm_9mF3', 'attributes': {'class': 'trustpilot-widget', 'data-locale': 'en-US', 'data-template-id': '5419b732fbfb950b10de65e5', 'data-businessunit-id': '5a83f9a5313a1a00014ccc43', 'data-style-height': '24px', 'data-style-width': '100%', 'data-token': ''}}, 'home_carousel': {'name': 'Carousel', 'source': 'https://trstp.lt/zWBFn4QFKF', 'attributes': {'class': 'trustpilot-widget', 'data-locale': 'en-US', 'data-template-id': '53aa8912dec7e10d38f59f36', 'data-businessunit-id': '5a83f9a5313a1a00014ccc43', 'data-style-height': '140px', 'data-style-width': '100%', 'data-theme': 'dark', 'data-token': '', 'data-stars': '4,5', 'data-review-languages': 'en'}}, 'listing': {'name': 'Slider', 'source': 'https://trstp.lt/Hi4VC94JHk', 'attributes': {'class': 'trustpilot-widget', 'data-locale': 'en-US', 'data-template-id': '54ad5defc6454f065c28af8b', 'data-businessunit-id': '5a83f9a5313a1a00014ccc43', 'data-style-height': '240px', 'data-style-width': '100%', 'data-token': '', 'data-stars': '4,5', 'data-review-languages': 'en'}}, 'checkout_side': {'name': 'Micro TrustScore', 'source': 'https://trstp.lt/Yzj3WexLk6', 'attributes': {'class': 'trustpilot-widget', 'data-locale': 'en-US', 'data-template-id': '5419b637fa0340045cd0c936', 'data-businessunit-id': '5a83f9a5313a1a00014ccc43', 'data-style-height': '20px', 'data-style-width': '100%', 'data-token': ''}}, 'checkout_bottom': {'name': 'Carousel', 'source': 'https://trstp.lt/4PBgblYI5V', 'attributes': {'class': 'trustpilot-widget', 'data-locale': 'en-US', 'data-template-id': '53aa8912dec7e10d38f59f36', 'data-businessunit-id': '5a83f9a5313a1a00014ccc43', 'data-style-height': '140px', 'data-style-width': '100%', 'data-token': '', 'data-stars': '4,5', 'data-review-languages': 'en'}}}}


def configure(apps, schema_editor):
    Page = apps.get_model('cms', 'SitePage')
    for page in Page.objects.using(schema_editor.connection.alias).filter(page_type='topbar'):
        extra = dict(page.extra or {})
        extra.setdefault('trustpilot_widgets', CONFIG)
        page.extra = extra
        page.save(update_fields=['extra'])


class Migration(migrations.Migration):
    dependencies = [('cms', '0078_remove_related_competition_grid')]
    operations = [migrations.RunPython(configure, migrations.RunPython.noop)]
