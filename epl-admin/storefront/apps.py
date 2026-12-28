from django.apps import AppConfig


class StorefrontConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'storefront'

    def ready(self):
        from . import checks  # noqa: F401
        from .jobs import install_receivers
        install_receivers()
        from .event_pages import install_receivers as install_event_page_receivers
        install_event_page_receivers()
        from django.db.models.signals import post_save
        from .public_ids import ensure_event_public_id
        post_save.connect(ensure_event_public_id, sender='api.Event', dispatch_uid='storefront.event_public_id')
