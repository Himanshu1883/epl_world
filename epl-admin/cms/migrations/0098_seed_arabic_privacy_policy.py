from django.db import migrations


def seed_privacy_policy(apps, schema_editor):
    from cms.privacy_policy_ar import translate_privacy_body

    sections = apps.get_model('cms', 'PageSection').objects.using(schema_editor.connection.alias)
    for section in sections.filter(page__slug='tix-legal-privacy-policy').exclude(body=''):
        extra = dict(section.extra or {})
        locales = dict(extra.get('i18n') or {})
        arabic = dict(locales.get('ar') or {})
        if arabic.get('body'):
            continue
        translated = translate_privacy_body(section.body)
        if translated:
            arabic['body'] = translated
            locales['ar'] = arabic
            extra['i18n'] = locales
            sections.filter(pk=section.pk).update(extra=extra)


class Migration(migrations.Migration):
    dependencies = [('cms', '0097_replace_seeded_event_claims')]
    operations = [migrations.RunPython(seed_privacy_policy, migrations.RunPython.noop)]
