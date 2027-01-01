from typing import Protocol

from backend.schemas.events import EventEnvelope


class EventPublisher(Protocol):

    def publish(
        self,
        event: EventEnvelope,
    ) -> object:

        ...