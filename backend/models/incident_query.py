
from dataclasses import dataclass

@dataclass(frozen=True)
class IncidentQuery:

    page: int = 1

    page_size: int = 20

    severity: str | None = None

    status: str | None = None

    sort_by: str = "created_at"

    sort_order: str = "desc"

    @property
    def offset(self) -> int:

        return (self.page - 1) * self.page_size