
import pytest

from uuid import uuid4

from backend.models.incident import Incident
from backend.models.incident_query import IncidentQuery

from backend.repositories.mysql_incident_repository import (
    MySQLIncidentRepository
)

from backend.core.exceptions import DuplicateIncidentError

pytestmark = pytest.mark.database

def test_insert_and_retrieve(db_session):

    repository = MySQLIncidentRepository(db_session, organization_id=1)

    incident_id = uuid4().int % (2**63 - 1) or 1

    incident = Incident(
        incident_id,
        "Database integration test",
        "P1"
    )

    repository.add(incident)

    result = repository.get_by_id(incident_id)

    assert result is not None

    assert result.title == incident.title

    assert result.severity == "P1"

def test_duplicate_incident(db_session):

    repository = MySQLIncidentRepository(db_session, organization_id=1)

    incident_id = uuid4().int % (2**63 - 1) or 1

    incident = Incident(
        incident_id,
        "Duplicate incident test",
        "P2"
    )

    repository.add(incident)

    with pytest.raises(DuplicateIncidentError):

        repository.add(incident)

    db_session.rollback()

def test_filter_and_pagination(db_session):

    repository = MySQLIncidentRepository(db_session, organization_id=1)

    for number in range(5):

        incident_id = uuid4().int % (2**63 - 1) or 1

        repository.add(
            Incident(
                incident_id,
                f"Pagination test {number}",
                "P1"
            )
        )

    query = IncidentQuery(
        severity="P1",
        status="OPEN",
        page=1,
        page_size=2
    )

    incidents, total = repository.find(query)

    assert len(incidents) == 2

    assert total >= 5

    assert all(
        incident.severity == "P1"
        for incident in incidents
    )

    assert all(
        incident.status == "OPEN"
        for incident in incidents
    )

def test_transaction_rollback(db_session):

    repository = MySQLIncidentRepository(db_session, organization_id=1)

    incident_id = uuid4().int % (2**63 - 1) or 1

    repository.add(
        Incident(
            incident_id,
            "Rollback test",
            "P3"
        )
    )

    db_session.rollback()

    assert repository.get_by_id(incident_id) is None