import json
import logging

from datetime import datetime, timezone


class JsonLogFormatter(logging.Formatter):

    def format(self, record):

        payload = {
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }

        for field in (
            "job_id",
            "worker_id",
            "job_type",
            "attempt_count",
            "duration_seconds",
            "provider",
        ):

            value = getattr(
                record,
                field,
                None,
            )

            if value is not None:

                payload[field] = value

        if record.exc_info:

            payload["exception_type"] = (
                record.exc_info[0].__name__
            )

        return json.dumps(
            payload,
            default=str,
        )


def configure_logging():

    handler = logging.StreamHandler()

    handler.setFormatter(
        JsonLogFormatter()
    )

    root_logger = logging.getLogger()

    root_logger.handlers.clear()

    root_logger.addHandler(handler)

    root_logger.setLevel(logging.INFO)