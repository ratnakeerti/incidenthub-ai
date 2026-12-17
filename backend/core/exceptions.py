
class ApplicationError(Exception):

    error_code = "APPLICATION_ERROR"

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class IncidentNotFoundError(ApplicationError):

    error_code = "INCIDENT_NOT_FOUND"

    def __init__(self, incident_id: int):
        super().__init__(
            f"Incident {incident_id} not found"
        )


class DuplicateIncidentError(ApplicationError):

    error_code = "DUPLICATE_INCIDENT"

    def __init__(self, incident_id: int):
        super().__init__(
            f"Incident {incident_id} already exists"
        )


class ConcurrentUpdateError(ApplicationError):

    error_code = "CONCURRENT_UPDATE"

    def __init__(self, incident_id: int):

        super().__init__(
            f"Incident {incident_id} was modified "
            "by another request. Reload and retry."
        )