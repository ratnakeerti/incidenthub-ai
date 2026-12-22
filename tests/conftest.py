
import pytest

from unittest.mock import Mock
from fastapi.testclient import TestClient

from backend.main import app
from backend.core.dependencies import (
    get_repository,
    get_notifier,
    get_ai_provider
)
from backend.repositories.incident_repository import (
    InMemoryIncidentRepository
)
from backend.services.notification import Notifier
from backend.services.ai_provider import AIProvider
from backend.services.incident_service import IncidentService

from backend.core.dependencies import get_unit_of_work
from backend.db.unit_of_work import UnitOfWork

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.core.config import get_settings

from backend.core.auth import get_current_user
from backend.models.user import User, UserRole

@pytest.fixture
def unit_of_work():
    return Mock(spec=UnitOfWork)

@pytest.fixture
def repository():
    return InMemoryIncidentRepository()


@pytest.fixture
def notifier():
    return Mock(spec=Notifier)


@pytest.fixture
def ai_provider():

    provider = Mock(spec=AIProvider)

    provider.analyze.return_value = {
        "summary": "Mock incident analysis"
    }

    provider.analyze_async.return_value = {
        "summary": "Mock asynchronous analysis"
    }

    return provider

@pytest.fixture
def service(
    repository,
    notifier,
    ai_provider,
    unit_of_work
):

    return IncidentService(
        repository=repository,
        notifier=notifier,
        ai_provider=ai_provider,
        unit_of_work=unit_of_work
    )


@pytest.fixture
def client(
    repository,
    notifier,
    ai_provider,
    unit_of_work
):

    previous_overrides = app.dependency_overrides.copy()

    app.dependency_overrides[get_repository] = (
        lambda: repository
    )

    app.dependency_overrides[get_notifier] = (
        lambda: notifier
    )

    app.dependency_overrides[get_ai_provider] = (
        lambda: ai_provider
    )

    app.dependency_overrides[get_unit_of_work] = (
        lambda: unit_of_work
    )
    app.dependency_overrides[get_current_user] = lambda: User(
        user_id=1,
        email="test@example.com",
        full_name="Test Admin",
        role=UserRole.ADMIN,
        is_active=True
    )

    try:
        with TestClient(app) as test_client:
            yield test_client

    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)


@pytest.fixture(scope="session")
def test_session_factory():

    settings = get_settings()

    test_url = settings.database_url.set(
        database="incidenthub_test"
    )

    if test_url.host not in (
        "localhost", "127.0.0.1"
    ):
        raise RuntimeError(
            "Database tests require local MySQL"
        )

    engine = create_engine(
        test_url,
        pool_pre_ping=True
    )

    factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False
    )

    try:

        yield factory

    finally:

        engine.dispose()

@pytest.fixture
def db_session(test_session_factory):

    with test_session_factory() as session:

        try:

            yield session

        finally:

            session.rollback()


@pytest.fixture(autouse=True)
def disable_rate_limit(monkeypatch):

    monkeypatch.setattr(
        get_settings(),
        "rate_limit_enabled",
        False
    )