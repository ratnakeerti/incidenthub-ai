class CacheKeys:

    PREFIX = "incidenthub:v1"

    @classmethod
    def incident(
        cls,
        organization_id: int,
        incident_id: int,
    ) -> str:

        return (
            f"{cls.PREFIX}"
            f":org:{organization_id}"
            f":incident:{incident_id}"
        )

    @classmethod
    def revoked_session(
        cls, user_id: int, session_id: str
    ) -> str:
        return f"{cls.PREFIX}:auth:revoked:{user_id}:{session_id}"
