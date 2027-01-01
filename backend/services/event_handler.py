import logging

from typing import Protocol

from backend.schemas.events import EventEnvelope


logger = logging.getLogger(__name__)


class EventHandler(Protocol):

    def handle(
        self,
        event: EventEnvelope,
    ) -> None:

        ...


class LoggingEventHandler:

    def handle(
        self,
        event: EventEnvelope,
    ) -> None:

        logger.info(
            "Event processed: "
            "event_id=%s "
            "event_type=%s "
            "organization_id=%s "
            "aggregate_id=%s "
            "correlation_id=%s",
            event.event_id,
            event.event_type,
            event.organization_id,
            event.aggregate_id,
            event.correlation_id,
        )