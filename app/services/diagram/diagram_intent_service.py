import time

import structlog
from openai import AsyncOpenAI
from pydantic import BaseModel

from app.config import settings
from app.models.diagram_models import (
    DiagramCommandRequest,
    DiagramCommandResponse,
    DiagramOperation,
)
from app.services.mcp_client.backend_mcp_client import BackendMcpClient
from app.utils.json_validator import validate_llm_output
from app.utils.prompt_loader import load_prompt_cached

logger = structlog.get_logger(__name__)

_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)


class _OperationsResult(BaseModel):
    operations: list[DiagramOperation]


async def execute_command(
    request: DiagramCommandRequest,
    mcp_client: BackendMcpClient,
) -> DiagramCommandResponse:
    """
    Orquesta el pipeline de Diagram Intent Builder:
    1. Interpreta el comando con el LLM → lista de operaciones.
    2. Envía las operaciones al BackendMcpClient para persistencia.
    3. Retorna la respuesta con las operaciones aplicadas.
    """
    start_ms = int(time.monotonic() * 1000)

    prompt = load_prompt_cached("diagram_intent_prompt.md")

    response = await _client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": request.command},
        ],
        response_format={"type": "json_object"},
        temperature=0.3,
    )

    raw_json = response.choices[0].message.content
    result = validate_llm_output(raw_json, _OperationsResult)

    if not result.operations:
        logger.warning(
            "diagram_intent_no_operations",
            policy_id=request.policy_id,
            command=request.command[:100],
        )
        return DiagramCommandResponse(
            success=False,
            applied_operations=[],
            updated_node_ids=[],
        )

    operations_as_dicts = [op.model_dump(exclude_none=True) for op in result.operations]

    backend_result = await mcp_client.apply_diagram_operation(
        policy_id=request.policy_id,
        operations=operations_as_dicts,
    )

    updated_node_ids: list[str] = backend_result.get("updatedNodeIds", [])
    elapsed_ms = int(time.monotonic() * 1000) - start_ms

    logger.info(
        "diagram_command_executed",
        policy_id=request.policy_id,
        operations_count=len(result.operations),
        updated_nodes=len(updated_node_ids),
        processing_time_ms=elapsed_ms,
    )

    return DiagramCommandResponse(
        success=True,
        applied_operations=result.operations,
        updated_node_ids=updated_node_ids,
    )
