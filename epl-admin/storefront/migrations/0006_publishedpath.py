from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('storefront', '0005_eventpublicid')]
    operations = [
        migrations.CreateModel(
            name='PublishedPath',
            fields=[
                ('path', models.CharField(max_length=255, primary_key=True, serialize=False)),
                ('identity', models.CharField(max_length=300)),
                ('first_seen', models.DateTimeField(auto_now_add=True)),
            ],
        ),
    ]
