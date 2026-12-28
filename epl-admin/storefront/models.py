from django.db import models


class PageSnapshot(models.Model):
    """A durable public projection and its coalesced rebuild request."""
    key = models.CharField(max_length=160, primary_key=True)
    requested_revision = models.PositiveBigIntegerField(default=1)
    built_revision = models.PositiveBigIntegerField(default=0)
    body = models.BinaryField(default=bytes)
    digest = models.CharField(max_length=64, blank=True)
    built_at = models.DateTimeField(null=True)
    error = models.CharField(max_length=120, blank=True)


class BreadcrumbOverride(models.Model):
    """Custom trail for a public path without an editable entity page."""
    path = models.CharField(max_length=512, primary_key=True)
    trail = models.JSONField()


class GuideEntry(models.Model):
    """Rebuildable routing index; canonical catalog models remain the source of truth."""
    path = models.CharField(max_length=300, primary_key=True)
    kind = models.CharField(max_length=20, db_index=True)
    source_id = models.CharField(max_length=255)
    name = models.CharField(max_length=255, db_index=True)
    detail = models.CharField(max_length=255, blank=True)
    image = models.CharField(max_length=1024, blank=True)


class CacheInvalidation(models.Model):
    """Coalesced durable delivery; failed webhooks remain pending across restarts."""
    tag = models.CharField(max_length=40, primary_key=True)
    token = models.CharField(max_length=32)
    delivered_token = models.CharField(max_length=32, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    retry_at = models.DateTimeField(null=True)
    error = models.CharField(max_length=80, blank=True)


class EventPublicId(models.Model):
    """Permanent URL identity, retained even if a supplier event is removed."""
    event_id = models.CharField(max_length=64, unique=True)


class PublishedPath(models.Model):
    """Remember published paths by stable catalogue identity across renames."""
    path = models.CharField(primary_key=True, max_length=255)
    identity = models.CharField(max_length=300)
    first_seen = models.DateTimeField(auto_now_add=True)


class WaitlistContent(models.Model):
    path = models.CharField(max_length=255, unique=True)
    introduction = models.TextField()
    faqs = models.JSONField(default=list, blank=True)
    published = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)
