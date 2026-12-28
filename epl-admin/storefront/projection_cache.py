"""Coordinate expensive, revision-keyed catalogue builds across Gunicorn workers."""
from time import sleep

from redis.exceptions import RedisError


def read_projection(cache, key, *, cached_only=False):
    try:
        value = cache.get(key)
        if value is not None or cached_only:
            return value
        # Let the first reader build. A short lease expires even if that worker
        # exits. Never hold up a request indefinitely if the builder fails.
        if not cache.add(key + ':building', 1, timeout=10):
            for delay in (0.05, 0.1, 0.2, 0.4, 0.8, 1.6):
                sleep(delay)
                value = cache.get(key)
                if value is not None:
                    return value
    except (RedisError, OSError):
        pass
    return None
