
from uuid import uuid4

import pytest

from backend.db.models.organization import (
    OrganizationModel
)

from backend.models.incident import Incident

from backend.models.incident_query import IncidentQuery

from backend.repositories.mysql_incident_repository import (
    MySQLIncidentRepository
)

pytestmark = pytest.mark.database

@pytest.fixture
def tenant_repositories(db_session):

    org_a = OrganizationModel(
        name=f"Tenant-A-{uuid4()}"
    )

    org_b = OrganizationModel(
        name=f"Tenant-B-{uuid4()}"
    )

    db_session.add_all([org_a, org_b])

    db_session.flush()

    repo_a = MySQLIncidentRepository(
        db_session,
        org_a.id
    )

    repo_b = MySQLIncidentRepository(
        db_session,
        org_b.id
    )

    incident_a = Incident(
        uuid4().int % (2**31 - 1) or 1,
        "Tenant A incident",
        "P1"
    )

    incident_b = Incident(
        uuid4().int % (2**31 - 1) or 1,
        "Tenant B incident",
        "P2"
    )

    repo_a.add(incident_a)

    repo_b.add(incident_b)

    return repo_a, repo_b, incident_a, incident_b

def test_cross_tenant_read(tenant_repositories):

    repo_a, repo_b, incident_a, incident_b = (
        tenant_repositories
    )

    assert repo_a.get_by_id(
        incident_a.incident_id
    ) is not None

    assert repo_a.get_by_id(
        incident_b.incident_id
    ) is None

    assert repo_b.get_by_id(
        incident_a.incident_id
    ) is None

def test_tenant_scoped_list(tenant_repositories):

    repo_a, repo_b, incident_a, incident_b = (
        tenant_repositories
    )

    assert {
        incident.incident_id
        for incident in repo_a.get_all()
    } == {incident_a.incident_id}

    assert {
        incident.incident_id
        for incident in repo_b.get_all()
    } == {incident_b.incident_id}

def test_tenant_scoped_pagination(tenant_repositories):

    repo_a, _, incident_a, _ = tenant_repositories

    items, total = repo_a.find(
        IncidentQuery()
    )

    assert total == 1

    assert len(items) == 1

    assert items[0].incident_id == (
        incident_a.incident_id
    )

def test_cross_tenant_delete(tenant_repositories):

    repo_a, repo_b, _, incident_b = (
        tenant_repositories
    )

    assert repo_a.delete(
        incident_b.incident_id
    ) is False

    assert repo_b.get_by_id(
        incident_b.incident_id
    ) is not None