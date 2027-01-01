import pytest

from pydantic import ValidationError

from backend.schemas.ai_analysis import (
    IncidentAnalysisRequest,
    IncidentAnalysisResult,
    demo_incident,
)
from backend.services.ai.factory import (
    create_ai_provider,
)
from backend.services.ai.mock_provider import (
    MockAIProvider,
)
from backend.services.ai.prompts import (
    PROMPT_VERSION,
    build_incident_prompt,
)

def test_valid_incident_request():

    incident = demo_incident()

    assert incident.severity == "high"

    assert incident.affected_service

def test_invalid_incident_severity():

    payload = demo_incident().model_dump()

    payload["severity"] = "unknown"

    with pytest.raises(ValidationError):

        IncidentAnalysisRequest(**payload)

def test_invalid_incident_description():

    payload = demo_incident().model_dump()

    payload["description"] = "short"

    with pytest.raises(ValidationError):

        IncidentAnalysisRequest(**payload)

def test_mock_provider():

    provider = MockAIProvider()

    result = provider.analyze_incident(
        demo_incident()
    )

    assert result.provider == "mock"

    assert result.model_id == "mock-v1"

    assert result.prompt_version == PROMPT_VERSION

    assert result.analysis.requires_human_review

    assert result.analysis.probable_root_causes

    assert result.analysis.recommended_actions

def test_invalid_confidence():

    provider = MockAIProvider()

    result = provider.analyze_incident(
        demo_incident()
    )

    payload = result.analysis.model_dump()

    payload["confidence"] = 1.5

    with pytest.raises(ValidationError):

        IncidentAnalysisResult(**payload)

def test_human_review_cannot_be_disabled():

    provider = MockAIProvider()

    result = provider.analyze_incident(
        demo_incident()
    )

    payload = result.analysis.model_dump()

    payload["requires_human_review"] = False

    with pytest.raises(ValidationError):

        IncidentAnalysisResult(**payload)

def test_prompt_contains_incident_data():

    incident = demo_incident()

    prompt = build_incident_prompt(incident)

    assert incident.title in prompt

    assert incident.affected_service in prompt

def test_factory_default_provider(monkeypatch):

    monkeypatch.delenv(
        "AI_PROVIDER",
        raising=False,
    )

    provider = create_ai_provider()

    assert isinstance(
        provider,
        MockAIProvider,
    )

def test_factory_invalid_provider(monkeypatch):

    monkeypatch.setenv(
        "AI_PROVIDER",
        "unsupported",
    )

    with pytest.raises(ValueError):

        create_ai_provider()

def test_bedrock_requires_model_id(monkeypatch):

    monkeypatch.setenv(
        "AI_PROVIDER",
        "bedrock",
    )

    monkeypatch.delenv(
        "BEDROCK_MODEL_ID",
        raising=False,
    )

    with pytest.raises(ValueError):

        create_ai_provider()