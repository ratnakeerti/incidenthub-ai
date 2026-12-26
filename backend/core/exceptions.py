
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

class DuplicateUserError(ApplicationError):

    error_code = "DUPLICATE_USER"

    def __init__(self):

        super().__init__(
            "A user with this email already exists"
        )

class InvalidCredentialsError(ApplicationError):

    error_code = "INVALID_CREDENTIALS"

    def __init__(self):

        super().__init__(
            "Invalid email or password"
        )

class AuthenticationRequiredError(ApplicationError):
    error_code = "AUTHENTICATION_REQUIRED"

    def __init__(self):

        super().__init__(
            "Invalid or expired access token"
        )

class InvalidRefreshTokenError(ApplicationError):

    error_code = "INVALID_REFRESH_TOKEN"

    def __init__(self):

        super().__init__(
            "Invalid or expired refresh token"
        )


class PermissionDeniedError(ApplicationError):

    error_code = "PERMISSION_DENIED"
    def __init__(self):

        super().__init__(
            "You do not have permission to perform this action"
        )

class RateLimitExceededError(ApplicationError):
    error_code = "RATE_LIMIT_EXCEEDED"

    def __init__(self, retry_after: int):
        self.retry_after = max(1, retry_after)
        super().__init__("Too many requests")


class RateLimitUnavailableError(ApplicationError):
    error_code = "RATE_LIMIT_UNAVAILABLE"

    def __init__(self):
        self.retry_after = 1
        super().__init__("Rate limiter temporarily unavailable")
