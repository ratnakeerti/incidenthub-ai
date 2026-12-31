from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

class IncidentAnalysisRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    title: str = Field(
        min_length=3,
        max_length=200,
    )

    description: str = Field(
        min_length=10,
        max_length=5000,
    )

    affected_service: str = Field(
        min_length=1,
        max_length=100,
    )

    severity: Literal[
        "low",
        "medium",
        "high",
        "critical",
    ]

class IncidentAnalysisResult(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    summary: str = Field(
        min_length=1,
        max_length=2000,
    )

    probable_root_causes: list[str] = Field(
        min_length=1,
        max_length=5,
    )

    recommended_actions: list[str] = Field(
        min_length=1,
        max_length=8,
    )

    suggested_severity: Literal[
        "low",
        "medium",
        "high",
        "critical",
    ]

    confidence: float = Field(
        ge=0.0,
        le=1.0,
    )

    requires_human_review: Literal[True] = True

class AIAnalysisExecutionResult(BaseModel):

    provider: str

    model_id: str

    prompt_version: str

    input_tokens: int | None = None

    output_tokens: int | None = None

    analysis: IncidentAnalysisResult

def demo_incident() -> IncidentAnalysisRequest:

    return IncidentAnalysisRequest(
        title="Payment API latency increased",
        description=(
            "The payment API is experiencing increased "
            "response times and database connection "
            "pool saturation."
        ),
        affected_service="payment-service",
        severity="high",
    )