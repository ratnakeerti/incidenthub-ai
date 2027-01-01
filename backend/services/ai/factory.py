import os

from backend.services.ai.base import AIProvider
from backend.services.ai.bedrock_provider import (
    BedrockAIProvider,
)
from backend.services.ai.mock_provider import (
    MockAIProvider,
)

def create_ai_provider() -> AIProvider:

    provider_name = os.getenv(
        "AI_PROVIDER",
        "mock",
    ).strip().lower()

    if provider_name == "mock":

        return MockAIProvider()

    if provider_name == "bedrock":

        model_id = os.getenv(
            "BEDROCK_MODEL_ID"
        )

        region_name = os.getenv(
            "AWS_REGION",
            os.getenv(
                "AWS_DEFAULT_REGION",
                "us-east-1",
            ),
        )

        if not model_id:

            raise ValueError(
                "BEDROCK_MODEL_ID must be configured"
            )

        return BedrockAIProvider(
            model_id=model_id,
            region_name=region_name,
        )

    raise ValueError(
        f"Unsupported AI provider: {provider_name}"
    )