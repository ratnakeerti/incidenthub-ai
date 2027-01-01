from datetime import datetime, timezone
from uuid import UUID, uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    AwareDatetime,
)


class EventEnvelope(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    event_id: UUID = Field(
        default_factory=uuid4
    )

    event_type: str = Field(
        min_length=1,
        max_length=100,
    )

    schema_version: int = Field(
        default=1,
        ge=1,
    )

    occurred_at: AwareDatetime = Field(
        default_factory=lambda: datetime.now(
            timezone.utc
        )
    )

    source: str = Field(
        default="incidenthub-ai",
        min_length=1,
        max_length=100,
    )

    correlation_id: UUID = Field(
        default_factory=uuid4
    )

    organization_id: int = Field(gt=0)

    aggregate_type: str = Field(
        min_length=1,
        max_length=50,
    )

    aggregate_id: int = Field(gt=0)

    payload: dict[str, JsonValue] = Field(
        default_factory=dict
    )

    @property
    def message_key(self) -> str:

        return (
            f"{self.organization_id}:"
            f"{self.aggregate_id}"
        )

    def to_kafka_value(self) -> bytes:

        return self.model_dump_json().encode(
            "utf-8"
        )

    def to_kafka_headers(
        self,
    ) -> list[tuple[str, bytes]]:

        return [
            (
                "event_id",
                str(self.event_id).encode("utf-8"),
            ),
            (
                "event_type",
                self.event_type.encode("utf-8"),
            ),
            (
                "schema_version",
                str(self.schema_version).encode(
                    "utf-8"
                ),
            ),
            (
                "correlation_id",
                str(self.correlation_id).encode(
                    "utf-8"
                ),
            ),
            (
                "organization_id",
                str(self.organization_id).encode(
                    "utf-8"
                ),
            ),
        ]