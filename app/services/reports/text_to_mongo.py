import time

import structlog
from openai import AsyncOpenAI
from pydantic import BaseModel

from app.config import settings
from app.models.report_models import ReportRequest, MongoQueryResult
from app.services.mcp_client.backend_mcp_client import BackendMcpClient
from app.services.reports.query_sanitizer import sanitize_pipeline
from app.utils.json_validator import validate_llm_output
from app.utils.prompt_loader import load_prompt_cached

logger = structlog.get_logger(__name__)

_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)


class _PipelineResult(BaseModel):
    collection: str
    pipeline: list[dict]


async def generate_and_execute(
    request: ReportRequest,
    mcp_client: BackendMcpClient,
) -> MongoQueryResult:
    """
    Orquesta el pipeline Text-to-Mongo:
    1. Genera el pipeline MongoDB con el LLM.
    2. Sanitiza el pipeline (lista blanca de stages).
    3. Envía el pipeline al BackendMcpClient para ejecución.
    4. Retorna el resultado estructurado.
    """
    start_ms = int(time.monotonic() * 1000)

    prompt = load_prompt_cached("text_to_mongo_prompt.md").replace(
        "{additional_context}", ""
    )

    response = await _client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": request.text},
        ],
        response_format={"type": "json_object"},
        temperature=0.0,
    )

    raw_json = response.choices[0].message.content
    pipeline_result = validate_llm_output(raw_json, _PipelineResult)

    sanitized_pipeline = sanitize_pipeline(pipeline_result.pipeline)

    raw_data = await mcp_client.execute_mongo_query(sanitized_pipeline)

    columns = list(raw_data[0].keys()) if raw_data else []
    elapsed_ms = int(time.monotonic() * 1000) - start_ms

    logger.info(
        "text_to_mongo_completed",
        collection=pipeline_result.collection,
        pipeline_stages=len(sanitized_pipeline),
        row_count=len(raw_data),
        processing_time_ms=elapsed_ms,
    )

    return MongoQueryResult(
        data=raw_data,
        columns=columns,
        row_count=len(raw_data),
        pipeline=sanitized_pipeline,
    )
