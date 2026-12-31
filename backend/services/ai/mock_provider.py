from backend.schemas.ai_analysis import (
    AIAnalysisExecutionResult,
    IncidentAnalysisRequest,
    IncidentAnalysisResult,
)
from backend.services.ai.base import AIProvider
from backend.services.ai.prompts import PROMPT_VERSION

class MockAIProvider(AIProvider):

    def analyze_incident(
        self,
        incident: IncidentAnalysisRequest,
    ) -> AIAnalysisExecutionResult:

        analysis = IncidentAnalysisResult(
            summary=(
                f"Simulated analysis of "
                f"{incident.affected_service}: "
                f"{incident.title}"
            ),
            probable_root_causes=[
                "Simulated hypothesis: resource saturation",
                "Simulated hypothesis: dependency latency",
            ],
            recommended_actions=[
                "Review application logs",
                "Check infrastructure metrics",
                "Inspect recent deployment changes",
                "Validate downstream dependencies",
            ],
            suggested_severity=incident.severity,
            confidence=0.5,
            requires_human_review=True,
        )

        return AIAnalysisExecutionResult(
            provider="mock",
            model_id="mock-v1",
            prompt_version=PROMPT_VERSION,
            input_tokens=0,
            output_tokens=0,
            analysis=analysis,
        )