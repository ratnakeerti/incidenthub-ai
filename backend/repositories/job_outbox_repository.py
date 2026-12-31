
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.db.models.job_outbox import JobOutbox
from backend.schemas.job import JobMessage


def utc_now() -> datetime:

    return datetime.now(
        timezone.utc
    ).replace(tzinfo=None)


class JobOutboxRepository:

    def __init__(self, session: Session):

        self._session = session

    def create(
        self,
        message: JobMessage,
    ) -> str:

        event_id = str(uuid4())

        event = JobOutbox(
            event_id=event_id,
            job_id=str(message.job_id),
            payload=message.model_dump_json(),
            created_at=utc_now(),
        )

        self._session.add(event)

        return event_id

    def list_unpublished(
        self,
        limit: int = 100,
    ) -> list[JobOutbox]:

        statement = (
            select(JobOutbox)
            .where(
                JobOutbox.published_at.is_(None)
            )
            .order_by(
                JobOutbox.created_at,
                JobOutbox.event_id,
            )
            .limit(limit)
        )

        return list(
            self._session.scalars(
                statement
            ).all()
        )

    def mark_published(
        self,
        event_id: str,
    ) -> bool:

        statement = (
            update(JobOutbox)
            .where(
                JobOutbox.event_id == event_id,
                JobOutbox.published_at.is_(None),
            )
            .values(
                published_at=utc_now(),
                publish_attempts=(
                    JobOutbox.publish_attempts + 1
                ),
            )
        )

        result = self._session.execute(
            statement
        )

        return result.rowcount == 1

    def record_publish_failure(
        self,
        event_id: str,
    ) -> None:

        statement = (
            update(JobOutbox)
            .where(
                JobOutbox.event_id == event_id,
                JobOutbox.published_at.is_(None),
            )
            .values(
                publish_attempts=(
                    JobOutbox.publish_attempts + 1
                )
            )
        )

        self._session.execute(statement)
