
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.models.incident import Incident
from backend.db.models.incident import IncidentModel
from backend.core.exceptions import (
    DuplicateIncidentError,
    IncidentNotFoundError
)
from backend.repositories.incident_repository import (
    IncidentRepository
)
from sqlalchemy.orm.exc import StaleDataError

from backend.core.exceptions import ConcurrentUpdateError
from sqlalchemy import func
from backend.models.incident_query import IncidentQuery

class MySQLIncidentRepository(IncidentRepository):

    def __init__(self, db: Session):
        self.db = db
        self._loaded_models: dict[int, IncidentModel] = {}

    @staticmethod
    def _to_domain(model: IncidentModel) -> Incident:

        incident = Incident(
            incident_id=model.id,
            title=model.title,
            severity=model.severity
        )

        if model.status == "RESOLVED":
            incident.resolve()

        return incident

    def add(self, incident: Incident) -> None:

        model = IncidentModel(
            id=incident.incident_id,
            title=incident.title,
            severity=incident.severity,
            status=incident.status
        )

        self.db.add(model)

        try:
            self.db.flush()

        except IntegrityError as exc:

            error_code = getattr(
                exc.orig, "args", (None,)
            )[0]

            if error_code == 1062:
                raise DuplicateIncidentError(
                    incident.incident_id
                ) from exc

            raise

    def save(self, incident: Incident) -> None:

        model = self._loaded_models.get(
            incident.incident_id
        )
        if model is None:
            model = self.db.get(
                IncidentModel,
                incident.incident_id
            )

        model.title = incident.title
        model.severity = incident.severity
        model.status = incident.status

        try:
            self.db.flush()

        except StaleDataError as exc:

            raise ConcurrentUpdateError(
                incident.incident_id
            ) from exc

    def get_by_id(
        self, incident_id: int
    ) -> Incident | None:

        model = self.db.get(
            IncidentModel,
            incident_id
        )

        if model is None:
            return None

        self._loaded_models[incident_id] = model

        return self._to_domain(model)


    def get_all(self) -> list[Incident]:

        stmt = select(IncidentModel).order_by(
            IncidentModel.id
        )

        models = self.db.scalars(stmt).all()

        return [
            self._to_domain(model)
            for model in models
        ]

    
    def delete(self, incident_id: int) -> bool:

        model = self.db.get(
            IncidentModel,
            incident_id
        )

        if model is None:
            return False

        self.db.delete(model)

        try:
            self.db.flush()

        except StaleDataError as exc:

            raise ConcurrentUpdateError(
                incident_id
            ) from exc

        return True

    
    def find(
        self, query: IncidentQuery
    ) -> tuple[list[Incident], int]:

        conditions = []

        if query.severity is not None:

            conditions.append(
                IncidentModel.severity == query.severity
            )

        if query.status is not None:

            conditions.append(
                IncidentModel.status == query.status
            )

        count_stmt = (
            select(func.count())
            .select_from(IncidentModel)
            .where(*conditions)
        )

        total = self.db.scalar(count_stmt) or 0

        sort_columns = {
            "id": IncidentModel.id,
            "created_at": IncidentModel.created_at,
            "severity": IncidentModel.severity
        }

        sort_column = sort_columns[query.sort_by]

        if query.sort_order == "asc":

            ordering = [
                sort_column.asc(),
                IncidentModel.id.asc()
            ]

        else:

            ordering = [
                sort_column.desc(),
                IncidentModel.id.desc()
            ]

        stmt = (
            select(IncidentModel)
            .where(*conditions)
            .order_by(*ordering)
            .offset(query.offset)
            .limit(query.page_size)
        )

        models = self.db.scalars(stmt).all()

        incidents = [
            self._to_domain(model)
            for model in models
        ]

        return incidents, total
