from unittest.mock import patch
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from rest_framework.response import Response
from api.services.public_read_cache import cached_public_response


@override_settings(PUBLIC_READ_LONG_CACHE_ENABLED=False, CACHES={
    'default': {'BACKEND':'django.core.cache.backends.locmem.LocMemCache','LOCATION':'epl-test'}
})
class PublicReadTests(SimpleTestCase):
    def test_short_entry_can_refresh_after_expiry(self):
        with patch('time.time',return_value=1000):
            cached_public_response('epl-test',lambda:Response({'rev':1}))
            self.assertEqual(cached_public_response('epl-test',lambda: self.fail()).data['rev'],1)
        with patch('time.time',return_value=1016):
            self.assertIsNone(cache.get('epl-test:swr3:lease'))
            self.assertEqual(cached_public_response('epl-test',lambda:Response({'rev':2})).data['rev'],2)

    def test_private_bypass(self):
        for n in range(2):
            self.assertEqual(cached_public_response(None,lambda:Response(n)).data,n)
