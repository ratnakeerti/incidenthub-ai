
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
def service(repository, notifier, ai_provider):

    return IncidentService(
        repository=repository,
        notifier=notifier,
        ai_provider=ai_provider
    )


@pytest.fixture
def client(repository, notifier, ai_provider):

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

    try:
        with TestClient(app) as test_client:
            yield test_client

    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)
