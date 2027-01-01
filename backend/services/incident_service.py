
import asyncio
import logging

from backend.db.unit_of_work import UnitOfWork
from backend.models.incident import Incident
from backend.services.notification import Notifier
from backend.services.ai_provider import AIProvider
from backend.repositories.incident_repository import (
    IncidentRepository
)
from backend.core.exceptions import (
    IncidentNotFoundError,
    DuplicateIncidentError
)
from backend.models.incident_query import IncidentQuery
from pydantic import ValidationError

from backend.core.cache_keys import CacheKeys
from backend.schemas.incident import IncidentResponse
from backend.services.cache_service import CacheService
from collections.abc import Callable
from uuid import UUID, uuid4

from backend.schemas.events import EventEnvelope
from backend.services.event_publisher import (
    EventPublisher,
)
from backend.services.incident_event_factory import (
    IncidentEventFactory,
)

logger = logging.getLogger(__name__)


class IncidentService:

    def __init__(
        self,
        repository: IncidentRepository,
        notifier: Notifier,
        ai_provider: AIProvider,
        unit_of_work: UnitOfWork,
        cache_service: CacheService | None = None,
        event_publisher: EventPublisher | None = None,
    ):

        self.repository = repository
        self.notifier = notifier
        self.ai_provider = ai_provider
        self.unit_of_work = unit_of_work
        self.cache_service = cache_service
        self.event_publisher = event_publisher

    def _publish_event(
        self,
        build_event: Callable[
            [],
            EventEnvelope | None,
        ],
    ) -> None:
        if self.event_publisher is None:
            return
        event = None
        try:
            event = build_event()
            if event is None:
                return
            self.event_publisher.publish(event)
        except Exception:
            logger.exception(
                "Incident event publication failed "
                "after database commit: "
                "event_id=%s event_type=%s "
                "organization_id=%s",
                event.event_id if event else None,
                event.event_type if event else None,
                self.repository.organization_id,
            )

    def _invalidate_incident_cache(self, incident_id: int) -> None:
        """Best-effort invalidation; call only after a successful commit."""
        if self.cache_service is None:
            return

        cache_key = CacheKeys.incident(
            organization_id=self.repository.organization_id,
            incident_id=incident_id,
        )
        if not self.cache_service.delete(cache_key):
            logger.warning(
                "Cache invalidation failed after database commit: %s",
                cache_key,
            )

    def create_incident(
        self,
        incident: Incident,
        correlation_id: UUID | None = None,
    ) -> dict:
        correlation_id = correlation_id or uuid4()
        try:
            self.repository.add(incident)
            self.unit_of_work.commit()

        except Exception:
            self.unit_of_work.rollback()
            raise

        self._invalidate_incident_cache(
            incident.incident_id
        )

        self._publish_event(
            lambda: IncidentEventFactory.created(
                incident=IncidentEventFactory.snapshot(
                    incident
                ),
                organization_id=(
                    self.repository.organization_id
                ),
                correlation_id=correlation_id,
            )
        )
        return self.process_incident(incident)

    def process_incident(self, incident: Incident) -> dict:

        if incident.is_critical(incident.severity):
            self.notifier.send(
                f"Critical incident: {incident.title}"
            )

        return self.ai_provider.analyze(
            incident.get_details()
        )

    def get_incident(self, incident_id: int) -> Incident:
        incident = self.repository.get_by_id(incident_id)
        if incident is None:
            raise IncidentNotFoundError(incident_id)
        return incident

    def get_all_incidents(self) -> list[Incident]:
        return self.repository.get_all()

    def update_incident(
        self,
        incident_id: int,
        updates: dict,
        correlation_id: UUID | None = None,
    ) -> Incident:
        correlation_id = correlation_id or uuid4()
        before = None

        try:
            incident = self.get_incident(
                incident_id
            )
            if self.event_publisher is not None:
                before = (
                    IncidentEventFactory.snapshot(
                        incident
                    )
                )
            if updates.get("title") is not None:
                incident.title = updates["title"]
            if updates.get("severity") is not None:
                incident.severity = (
                    updates["severity"]
                )
            status = updates.get("status")
            if (
                status is not None
                and status != incident.status
            ):
                if status == "RESOLVED":
                    incident.resolve()
                elif status == "OPEN":
                    incident.reopen()
            self.repository.save(incident)
            self.unit_of_work.commit()

        except Exception:
            self.unit_of_work.rollback()
            raise

        self._invalidate_incident_cache(
            incident_id
        )
        if before is not None:
            self._publish_event(
                lambda: IncidentEventFactory.updated(
                    before=before,
                    after=(
                        IncidentEventFactory.snapshot(
                            incident
                        )
                    ),
                    organization_id=(
                        self.repository.organization_id
                    ),
                    correlation_id=correlation_id,
                )
            )
        return incident

    def delete_incident(
        self,
        incident_id: int,
        correlation_id: UUID | None = None,
    ) -> None:
        correlation_id = correlation_id or uuid4()
        before = None

        try:
            if self.event_publisher is not None:
                incident = self.get_incident(
                    incident_id
                )
                before = (
                    IncidentEventFactory.snapshot(
                        incident
                    )
                )
            if not self.repository.delete(
                incident_id
            ):
                raise IncidentNotFoundError(
                    incident_id
                )
            self.unit_of_work.commit()

        except Exception:
            self.unit_of_work.rollback()
            raise

        self._invalidate_incident_cache(
            incident_id
        )
        if before is not None:
            self._publish_event(
                lambda: IncidentEventFactory.deleted(
                    incident=before,
                    organization_id=(
                        self.repository.organization_id
                    ),
                    correlation_id=correlation_id,
                )
            )


    async def analyze_all_incidents(self) -> list[dict]:

        incidents = self.repository.get_all()

        tasks = [
            self.ai_provider.analyze_async(
                incident.get_details()
            )
            for incident in incidents
        ]

        return await asyncio.gather(*tasks)



    def find_incidents(
        self, query: IncidentQuery
    ) -> dict:

        try:

            incidents, total = self.repository.find(query)

            total_pages = (
                total + query.page_size - 1
            ) // query.page_size

            return {
                "items": [
                    incident.get_details()
                    for incident in incidents
                ],

                "total": total,

                "page": query.page,

                "page_size": query.page_size,

                "total_pages": total_pages,

                "has_next": query.page < total_pages,

                "has_previous": query.page > 1
            }

        finally:

            self.unit_of_work.rollback()

    def get_cached_incident(
        self,
        incident_id: int,
        organization_id: int,
    ) -> IncidentResponse | None:

        if organization_id != self.repository.organization_id:
            return None
        cache_key = CacheKeys.incident(
            organization_id=organization_id,
            incident_id=incident_id,
        )

        # Step 1: Check Redis
        if self.cache_service is not None:

            cached_data = self.cache_service.get(cache_key)

            if cached_data is not None:
                try:
                    response = IncidentResponse.model_validate(cached_data)
                    if response.id == incident_id:
                        return response
                except ValidationError:
                    pass

                # Invalid or mismatched cached data: discard and reload.
                self.cache_service.delete(cache_key)

        # Step 2: Retrieve from MySQL
        incident = self.repository.get_by_id(
            incident_id
        )

        if incident is None:
            return None

        # The repository already enforces organization scope.
        # Incident has incident_id, not id or organization_id.
        response = IncidentResponse.model_validate(
            incident.get_details()
        )

        # Step 3: Populate Redis
        if self.cache_service is not None:

            self.cache_service.set(
                key=cache_key,
                value=response.model_dump(mode="json"),
            )

        return response
