"""Rate limits that count visitors, not the storefront server.

Every storefront request reaches the API from the storefront's own server (127.0.0.1 behind the
proxy), so plain DRF throttles put all visitors in one budget: a busy minute — or a load test —
turned into 429s and error pages for everyone. The storefront sends our API key and, for calls it
makes on a visitor's behalf (cart, checkout, forms…), that visitor's IP in ``X-Client-IP``. The
header is trusted only with our API key (or in DEBUG when no key is set), so outside callers
can't choose their own bucket.
"""
from __future__ import annotations

import ipaddress
import secrets

from django.conf import settings
from rest_framework import throttling

from cms.api_key import get_effective_api_key


def from_storefront(request) -> bool:
    """The request carries our API key (only the storefront server has it)."""
    expected = get_effective_api_key()
    if not expected:
        return settings.DEBUG
    provided = request.META.get('HTTP_X_API_KEY', '').strip()
    return bool(provided) and secrets.compare_digest(provided, expected)


def visitor_ip(request) -> str:
    """The visitor's IP the storefront passed on, or '' when there is none we can trust."""
    value = request.META.get('HTTP_X_CLIENT_IP', '').strip()
    if not value or not from_storefront(request):
        return ''
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return ''


class VisitorIdentMixin:
    def get_ident(self, request):
        return visitor_ip(request) or super().get_ident(request)


class ScopedRateThrottle(VisitorIdentMixin, throttling.ScopedRateThrottle):
    """Per-visitor scoped limits (cart, checkout, forms, sign-in…)."""


class AnonRateThrottle(VisitorIdentMixin, throttling.AnonRateThrottle):
    """The general limit. The storefront's own page-building calls (our key, no visitor IP) are
    not limited here: they are the whole site's traffic, already cached, and Cloudflare sits in
    front of the visitors. Calls made for a visitor are limited per visitor."""

    def allow_request(self, request, view):
        if from_storefront(request) and not visitor_ip(request):
            return True
        return super().allow_request(request, view)
