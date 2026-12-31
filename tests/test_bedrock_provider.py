from unittest.mock import Mock

import pytest

from botocore.exceptions import (
    ClientError,
    ReadTimeoutError,
)

from backend.schemas.ai_analysis import (
    demo_incident,
)
from backend.services.ai.bedrock_provider import (
    BedrockAIProvider,
)
from backend.services.ai.mock_provider import (
    MockAIProvider,
)
from backend.services.retry_policy import (
    PermanentJobError,
    RetryableJobError,
)

@pytest.fixture
def bedrock_provider():

    client = Mock()

    provider = BedrockAIProvider(
        model_id="test-model",
        region_name="us-east-1",
        client=client,
    )

    return provider, client

def test_bedrock_success(bedrock_provider):

    provider, client = bedrock_provider

    mock_result = (
        MockAIProvider().analyze_incident(
            demo_incident()
        )
    )

    client.converse.return_value = {
        "stopReason": "end_turn",
        "output": {
            "message": {
                "content": [
                    {
                        "text": (
                            mock_result.analysis
                            .model_dump_json()
                        )
                    }
                ]
            }
        },
        "usage": {
            "inputTokens": 100,
            "outputTokens": 50,
        },
    }

    result = provider.analyze_incident(
        demo_incident()
    )

    assert result.provider == "aws-bedrock"

    assert result.model_id == "test-model"

    assert result.input_tokens == 100

    assert result.output_tokens == 50

    assert result.analysis.requires_human_review

    client.converse.assert_called_once()

def test_bedrock_throttling(bedrock_provider):

    provider, client = bedrock_provider

    client.converse.side_effect = ClientError(
        {
            "Error": {
                "Code": "ThrottlingException",
                "Message": "Too many requests",
            }
        },
        "Converse",
    )

    with pytest.raises(RetryableJobError):

        provider.analyze_incident(
            demo_incident()
        )

def test_bedrock_access_denied(bedrock_provider):

    provider, client = bedrock_provider

    client.converse.side_effect = ClientError(
        {
            "Error": {
                "Code": "AccessDeniedException",
                "Message": "Access denied",
            }
        },
        "Converse",
    )

    with pytest.raises(PermanentJobError):

        provider.analyze_incident(
            demo_incident()
        )

def test_bedrock_timeout(bedrock_provider):

    provider, client = bedrock_provider

    client.converse.side_effect = ReadTimeoutError(
        endpoint_url="https://example.com"
    )

    with pytest.raises(RetryableJobError):

        provider.analyze_incident(
            demo_incident()
        )

def test_bedrock_invalid_json(bedrock_provider):

    provider, client = bedrock_provider

    client.converse.return_value = {
        "stopReason": "end_turn",
        "output": {
            "message": {
                "content": [
                    {
                        "text": "Invalid JSON response"
                    }
                ]
            }
        },
    }

    with pytest.raises(PermanentJobError):

        provider.analyze_incident(
            demo_incident()
        )

def test_bedrock_incomplete_response(
    bedrock_provider,
):

    provider, client = bedrock_provider

    client.converse.return_value = {
        "stopReason": "max_tokens",
    }

    with pytest.raises(PermanentJobError):

        provider.analyze_incident(
            demo_incident()
        )