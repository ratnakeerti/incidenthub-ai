from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class IncidentEventType(str, Enum):

    CREATED = "incident.created"

    UPDATED = "incident.updated"

    RESOLVED = "incident.resolved"

    REOPENED = "incident.reopened"

    DELETED = "incident.deleted"


class IncidentSnapshot(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    incident_id: int = Field(gt=0)

    title: str

    severity: Literal[
        "P1",
        "P2",
        "P3",
        "P4",
    ]

    status: Literal[
        "OPEN",
        "RESOLVED",
    ]


class IncidentCreatedPayload(BaseModel):

    incident: IncidentSnapshot


class IncidentUpdatedPayload(BaseModel):

    before: IncidentSnapshot

    after: IncidentSnapshot

    changed_fields: list[
        Literal["title", "severity", "status"]
    ] = Field(min_length=1)


class IncidentDeletedPayload(BaseModel):

    incident: IncidentSnapshot