from django.db import migrations

from api.services.six_nations_2027 import FIXTURES, kickoff_fields


def correct_kickoffs(apps, schema_editor):
    events = apps.get_model('api', 'Event').objects.using(schema_editor.connection.alias)
    for event in events.filter(pk__in=FIXTURES, catalog_locked=False):
        fields = kickoff_fields(event)
        if fields:
            events.filter(pk=event.pk).update(**fields)


class Migration(migrations.Migration):
    dependencies = [('api', '0049_venue_banner_image')]
    operations = [migrations.RunPython(correct_kickoffs, migrations.RunPython.noop)]
