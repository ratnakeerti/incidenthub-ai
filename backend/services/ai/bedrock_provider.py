import boto3

from botocore.config import Config
from botocore.exceptions import (
    BotoCoreError,
    ClientError,
    ConnectionClosedError,
    ConnectTimeoutError,
    EndpointConnectionError,
    ReadTimeoutError,
)
from pydantic import ValidationError

from backend.schemas.ai_analysis import (
    AIAnalysisExecutionResult,
    IncidentAnalysisRequest,
    IncidentAnalysisResult,
)
from backend.services.ai.base import AIProvider
from backend.services.ai.prompts import (
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    build_incident_prompt,
)
from backend.services.retry_policy import (
    PermanentJobError,
    RetryableJobError,
)

class BedrockAIProvider(AIProvider):

    RETRYABLE_ERROR_CODES = {
        "ThrottlingException",
        "ServiceUnavailableException",
        "InternalServerException",
        "ModelTimeoutException",
        "ModelNotReadyException",
    }

    def __init__(
        self,
        model_id: str,
        region_name: str,
        client=None,
    ):

        self._model_id = model_id

        self._client = (
            client
            if client is not None
            else boto3.client(
                "bedrock-runtime",
                region_name=region_name,
                config=Config(
                    connect_timeout=3,
                    read_timeout=25,
                    retries={
                        "mode": "standard",
                        "total_max_attempts": 1,
                    },
                ),
            )
        )

    def analyze_incident(
        self,
        incident: IncidentAnalysisRequest,
    ) -> AIAnalysisExecutionResult:

        prompt = build_incident_prompt(incident)

        try:

            response = self._client.converse(
                modelId=self._model_id,
                system=[
                    {
                        "text": SYSTEM_PROMPT,
                    }
                ],
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "text": prompt,
                            }
                        ],
                    }
                ],
                inferenceConfig={
                    "maxTokens": 1500,
                    "temperature": 0.1,
                },
            )

        except ClientError as exc:

            error_code = exc.response.get(
                "Error", {}
            ).get("Code", "Unknown")

            if error_code in self.RETRYABLE_ERROR_CODES:

                raise RetryableJobError(
                    f"Temporary Bedrock error: {error_code}"
                ) from None

            raise PermanentJobError(
                f"Bedrock request failed: {error_code}"
            ) from None

        except (
            ConnectTimeoutError,
            ReadTimeoutError,
            EndpointConnectionError,
            ConnectionClosedError,
        ):

            raise RetryableJobError(
                "Temporary Bedrock connection failure"
            ) from None

        except BotoCoreError:

            raise PermanentJobError(
                "Bedrock SDK or configuration failure"
            ) from None

        if response.get("stopReason") != "end_turn":

            raise PermanentJobError(
                "Bedrock did not return a complete response"
            )

        try:

            content = response[
                "output"
            ]["message"]["content"]

            response_text = "".join(
                block["text"]
                for block in content
                if "text" in block
            )

            analysis = (
                IncidentAnalysisResult.model_validate_json(
                    response_text
                )
            )

        except (
            KeyError,
            TypeError,
            ValidationError,
        ):

            raise PermanentJobError(
                "Bedrock returned an invalid analysis response"
            ) from None

        usage = response.get("usage", {})

        return AIAnalysisExecutionResult(
            provider="aws-bedrock",
            model_id=self._model_id,
            prompt_version=PROMPT_VERSION,
            input_tokens=usage.get("inputTokens"),
            output_tokens=usage.get("outputTokens"),
            analysis=analysis,
        )