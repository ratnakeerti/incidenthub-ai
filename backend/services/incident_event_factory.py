from uuid import UUID

from backend.models.incident import Incident

from backend.schemas.events import EventEnvelope

from backend.schemas.incident_events import (
    IncidentEventType,
    IncidentSnapshot,
    IncidentCreatedPayload,
    IncidentUpdatedPayload,
    IncidentDeletedPayload,
)


class IncidentEventFactory:

    @staticmethod
    def snapshot(
        incident: Incident,
    ) -> IncidentSnapshot:

        return IncidentSnapshot(
            incident_id=incident.incident_id,
            title=incident.title,
            severity=incident.severity,
            status=incident.status,
        )

    @staticmethod
    def _build_event(
        event_type: IncidentEventType,
        organization_id: int,
        incident_id: int,
        correlation_id: UUID,
        payload: dict,
    ) -> EventEnvelope:

        return EventEnvelope(
            event_type=event_type.value,
            schema_version=1,
            organization_id=organization_id,
            aggregate_type="incident",
            aggregate_id=incident_id,
            correlation_id=correlation_id,
            payload=payload,
        )

    @classmethod
    def created(
        cls,
        incident: IncidentSnapshot,
        organization_id: int,
        correlation_id: UUID,
    ) -> EventEnvelope:

        payload = IncidentCreatedPayload(
            incident=incident
        )

        return cls._build_event(
            event_type=IncidentEventType.CREATED,
            organization_id=organization_id,
            incident_id=incident.incident_id,
            correlation_id=correlation_id,
            payload=payload.model_dump(mode="json"),
        )

    @classmethod
    def updated(
        cls,
        before: IncidentSnapshot,
        after: IncidentSnapshot,
        organization_id: int,
        correlation_id: UUID,
    ) -> EventEnvelope | None:

        if before.incident_id != after.incident_id:

            raise ValueError(
                "Incident snapshot IDs do not match"
            )

        changed_fields = [
            field
            for field in (
                "title",
                "severity",
                "status",
            )
            if getattr(before, field)
            != getattr(after, field)
        ]

        if not changed_fields:

            return None

        event_type = IncidentEventType.UPDATED

        if before.status != after.status:

            if after.status == "RESOLVED":

                event_type = (
                    IncidentEventType.RESOLVED
                )

            elif after.status == "OPEN":

                event_type = (
                    IncidentEventType.REOPENED
                )

        payload = IncidentUpdatedPayload(
            before=before,
            after=after,
            changed_fields=changed_fields,
        )

        return cls._build_event(
            event_type=event_type,
            organization_id=organization_id,
            incident_id=after.incident_id,
            correlation_id=correlation_id,
            payload=payload.model_dump(mode="json"),
        )

    @classmethod
    def deleted(
        cls,
        incident: IncidentSnapshot,
        organization_id: int,
        correlation_id: UUID,
    ) -> EventEnvelope:

        payload = IncidentDeletedPayload(
            incident=incident
        )

        return cls._build_event(
            event_type=IncidentEventType.DELETED,
            organization_id=organization_id,
            incident_id=incident.incident_id,
            correlation_id=correlation_id,
            payload=payload.model_dump(mode="json"),
        )