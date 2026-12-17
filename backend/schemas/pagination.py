
from typing import Literal

from pydantic import BaseModel, Field

from backend.schemas.incident import IncidentResponse

class IncidentQueryParams(BaseModel):

    page: int = Field(default=1, ge=1)

    page_size: int = Field(
        default=20,
        ge=1,
        le=100
    )

    severity: Literal[
        "P1", "P2", "P3", "P4"
    ] | None = None

    status: Literal[
        "OPEN", "RESOLVED"
    ] | None = None

    sort_by: Literal[
        "id", "created_at", "severity"
    ] = "created_at"

    sort_order: Literal[
        "asc", "desc"
    ] = "desc"

class PaginatedIncidentResponse(BaseModel):

    items: list[IncidentResponse]

    total: int

    page: int

    page_size: int

    total_pages: int

    has_next: bool

    has_previous: bool