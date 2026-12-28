from .models import EventPublicId


def ensure_event_public_id(sender, instance, raw=False, using='default', **kwargs):
    if not raw:
        EventPublicId.objects.using(using).get_or_create(event_id=str(instance.pk))
