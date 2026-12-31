from abc import ABC, abstractmethod

from backend.schemas.ai_analysis import (
    AIAnalysisExecutionResult,
    IncidentAnalysisRequest,
)

class AIProvider(ABC):

    @abstractmethod
    def analyze_incident(
        self,
        incident: IncidentAnalysisRequest,
    ) -> AIAnalysisExecutionResult:

        raise NotImplementedError