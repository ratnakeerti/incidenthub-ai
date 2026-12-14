
from typing import Literal
from pydantic import BaseModel, Field


class IncidentCreate(BaseModel):

    incident_id: int = Field(gt=0)
    title: str = Field(min_length=3, max_length=200)
    severity: Literal["P1", "P2", "P3", "P4"]


class IncidentResponse(BaseModel):

    id: int
    title: str
    severity: str
    status: str

class IncidentUpdate(BaseModel):

    title: str | None = Field(
        default=None,
        min_length=3,
        max_length=200
    )

    severity: Literal["P1", "P2", "P3", "P4"] | None = None

    status: Literal["OPEN", "RESOLVED"] | None = None