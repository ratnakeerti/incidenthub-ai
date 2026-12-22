
from uuid import uuid4

import pytest

from sqlalchemy.orm.exc import StaleDataError

from backend.db.session import SessionLocal
from backend.db.models.incident import IncidentModel

@pytest.mark.database
def test_optimistic_locking(test_session_factory):

    incident_id = uuid4().int % (2**63 - 1) or 1

    with test_session_factory() as setup:

        incident = IncidentModel(
            id=incident_id,
            title="Concurrency test",
            severity="P3",
            status="OPEN",
            organization_id=1
        )

        setup.add(incident)
        setup.commit()

    try:

        with test_session_factory() as session_a, \
             test_session_factory() as session_b:

            incident_a = session_a.get(
                IncidentModel, incident_id
            )

            incident_b = session_b.get(
                IncidentModel, incident_id
            )

            assert incident_a.version == 1
            assert incident_b.version == 1

            incident_a.severity = "P1"
            session_a.commit()

            assert incident_a.version == 2

            incident_b.severity = "P2"

            with pytest.raises(StaleDataError):
                session_b.commit()

            session_b.rollback()

        with test_session_factory() as verification:

            incident = verification.get(
                IncidentModel, incident_id
            )

            assert incident.severity == "P1"
            assert incident.version == 2

    finally:

        with test_session_factory() as cleanup:

            incident = cleanup.get(
                IncidentModel, incident_id
            )

            if incident is not None:
                cleanup.delete(incident)
                cleanup.commit()
