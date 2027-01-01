import logging

from threading import Event, Thread

from sqlalchemy.exc import SQLAlchemyError

from backend.repositories.background_job_repository import (
    BackgroundJobRepository,
)


logger = logging.getLogger(__name__)


class JobHeartbeat:

    def __init__(
        self,
        session_factory,
        job_id,
        execution_token: str,
        interval_seconds: int = 15,
        lease_seconds: int = 60,
    ):

        if not 0 < interval_seconds < lease_seconds:

            raise ValueError(
                "Heartbeat interval must be "
                "shorter than the execution lease"
            )

        self._session_factory = session_factory

        self._job_id = job_id

        self._execution_token = execution_token

        self._interval_seconds = interval_seconds

        self._lease_seconds = lease_seconds

        self._stop_event = Event()

        self._ownership_lost = Event()

        self._thread = Thread(
            target=self._run,
            name=f"heartbeat-{job_id}",
            daemon=True,
        )

    @property
    def ownership_lost(self) -> bool:

        return self._ownership_lost.is_set()

    def renew_once(self) -> bool:

        with self._session_factory() as session:

            with session.begin():

                repository = (
                    BackgroundJobRepository(session)
                )

                renewed = repository.renew_lease(
                    job_id=self._job_id,
                    execution_token=(
                        self._execution_token
                    ),
                    lease_seconds=self._lease_seconds,
                )

        if not renewed:

            self._ownership_lost.set()

            logger.warning(
                "job_ownership_lost",
                extra={
                    "job_id": str(self._job_id),
                },
            )

        return renewed

    def _run(self):

        while not self._stop_event.wait(
            self._interval_seconds
        ):

            try:

                if not self.renew_once():

                    return

            except SQLAlchemyError:

                logger.warning(
                    "job_heartbeat_database_error",
                    extra={
                        "job_id": str(self._job_id),
                    },
                )

    def start(self):

        self._thread.start()

    def stop(self):

        self._stop_event.set()

        self._thread.join(timeout=5)

        if self._thread.is_alive():

            logger.warning(
                "job_heartbeat_shutdown_timeout",
                extra={
                    "job_id": str(self._job_id),
                },
            )

    def __enter__(self):

        self.start()

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):

        self.stop()