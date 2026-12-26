from collections.abc import Callable
from typing import Any

from backend.core.cache import RedisCache
from backend.core.cache_keys import CacheKeys


class IncidentCacheService:

    CACHE_TTL = 300

    def __init__(
        self,
        cache: RedisCache,
        organization_id: int,
    ):
        self._cache = cache
        self._organization_id = organization_id

    def get_incident(
        self,
        incident_id: int,
        loader: Callable[[], dict[str, Any] | None],
    ) -> dict[str, Any] | None:

        key = CacheKeys.incident(
            self._organization_id,
            incident_id,
        )

        # Step 1: Check Redis
        cached = self._cache.get(key)

        if cached is not None:
            return cached

        # Step 2: Load from MySQL
        incident = loader()

        if incident is None:
            return None

        # Step 3: Populate Redis
        self._cache.set(
            key,
            incident,
            ttl=self.CACHE_TTL,
        )

        return incident

    def invalidate(self, incident_id: int) -> bool:

        key = CacheKeys.incident(
            self._organization_id,
            incident_id,
        )

        return self._cache.delete(key)