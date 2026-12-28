from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('storefront', '0006_publishedpath')]
    operations = [
        migrations.CreateModel(
            name='WaitlistContent',
            fields=[
                ('id', models.BigAutoField(primary_key=True, serialize=False, auto_created=True, verbose_name='ID')),
                ('path', models.CharField(max_length=255, unique=True)),
                ('introduction', models.TextField()),
                ('faqs', models.JSONField(default=list, blank=True)),
                ('published', models.BooleanField(default=False)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
        ),
    ]
