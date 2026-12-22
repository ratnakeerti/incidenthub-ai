import logging

logger = logging.getLogger("incidenthub.security")


def audit_event(
    event: str,
    user_id: int | None = None,
    organization_id: int | None = None
) -> None:

    logger.info(
        "security_event=%s user_id=%s organization_id=%s",
        event,
        user_id,
        organization_id
    )