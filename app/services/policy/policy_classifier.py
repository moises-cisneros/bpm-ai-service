import json
import time

import structlog
from openai import AsyncOpenAI
from pydantic import BaseModel

from app.config import settings
from app.models.policy_models import (
    PolicyClassificationRequest,
    PolicyClassificationResponse,
    PolicySummary,
)
from app.services.mcp_client.backend_mcp_client import (
    BackendMcpClient,
    CONFIDENCE_REQUIRES_HUMAN_APPROVAL,
)
from app.services.stt import whisper_service
from app.utils.json_validator import validate_llm_output
from app.utils.prompt_loader import load_prompt_cached

logger = structlog.get_logger(__name__)

_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)


class _ClassificationResult(BaseModel):
    policy_id: str
    policy_name: str
    confidence: float
    reasoning: str


def _catalog_to_json(catalog: list[PolicySummary]) -> str:
    return json.dumps(
        [p.model_dump() for p in catalog],
        ensure_ascii=False,
        indent=2,
    )


async def classify(
    request: PolicyClassificationRequest,
    mcp_client: BackendMcpClient,
) -> PolicyClassificationResponse:
    """
    Orquesta el pipeline de clasificación de política:
    1. Transcribe audio si viene en audio_base64.
    2. Obtiene el catálogo de políticas del backend.
    3. Llama al LLM para clasificar la política más adecuada.
    4. Aplica lógica de threshold de confianza.
    """
    start_ms = int(time.monotonic() * 1000)

    if request.audio_base64:
        description, _ = await whisper_service.transcribe(request.audio_base64)
    else:
        description = request.text

    catalog = await mcp_client.get_policies_catalog()

    prompt_template = load_prompt_cached("policy_classifier_prompt.md")
    prompt = prompt_template.replace("{policies_catalog}", _catalog_to_json(catalog))

    response = await _client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": description},
        ],
        response_format={"type": "json_object"},
        temperature=0.2,
    )

    raw_json = response.choices[0].message.content
    result = validate_llm_output(raw_json, _ClassificationResult)

    requires_human_approval = result.confidence < CONFIDENCE_REQUIRES_HUMAN_APPROVAL
    elapsed_ms = int(time.monotonic() * 1000) - start_ms

    logger.info(
        "policy_classification_completed",
        policy_id=result.policy_id,
        confidence=result.confidence,
        requires_human_approval=requires_human_approval,
        processing_time_ms=elapsed_ms,
    )

    return PolicyClassificationResponse(
        policy_id=result.policy_id,
        policy_name=result.policy_name,
        confidence=result.confidence,
        reasoning=result.reasoning,
        requires_human_approval=requires_human_approval,
    )
