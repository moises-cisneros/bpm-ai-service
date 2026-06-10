from typing import Any

import structlog
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from app.models.voice_models import TranscriptionRequest, FormFillRequest
from app.models.policy_models import PolicyClassificationRequest
from app.models.report_models import ReportRequest
from app.services.stt import whisper_service
from app.services.form_fill import form_fill_service
from app.services.policy import policy_classifier
from app.services.reports import text_to_mongo
from app.services.mcp_client.backend_mcp_client import BackendMcpClient
from app.utils.json_validator import LLMOutputValidationError
from app.utils.audio_utils import prepare_audio_for_whisper

router = APIRouter(prefix="/mcp/tools", tags=["mcp-server"])
logger = structlog.get_logger(__name__)


class McpToolDefinition(BaseModel):
    name: str
    description: str
    input_schema: dict[str, Any]


MCP_TOOLS: list[McpToolDefinition] = [
    McpToolDefinition(
        name="transcribe_audio",
        description="Transcribe un audio en base64 a texto usando OpenAI Whisper (idioma: español).",
        input_schema={
            "type": "object",
            "properties": {
                "audio_base64": {
                    "type": "string",
                    "description": "Audio codificado en base64",
                },
            },
            "required": ["audio_base64"],
        },
    ),
    McpToolDefinition(
        name="fill_form_from_audio",
        description=(
            "Transcribe audio y extrae automáticamente los valores de los campos de un formulario "
            "usando LLM. Retorna los campos con sus valores y puntaje de confianza."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "audio_base64": {"type": "string"},
                "form_schema": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Lista de FormField (field_id, label, field_type, required, options)",
                },
                "policy_id": {"type": "string"},
                "node_id": {"type": "string"},
            },
            "required": ["audio_base64", "form_schema", "policy_id", "node_id"],
        },
    ),
    McpToolDefinition(
        name="classify_policy",
        description=(
            "Clasifica automáticamente qué política de negocio corresponde a una descripción "
            "de cliente (texto o audio). Retorna el id de la política y la confianza."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "audio_base64": {
                    "type": "string",
                    "description": "Audio en base64 (opcional)",
                },
                "text": {
                    "type": "string",
                    "description": "Texto de descripción (opcional)",
                },
            },
            "anyOf": [
                {"required": ["audio_base64"]},
                {"required": ["text"]},
            ],
        },
    ),
    McpToolDefinition(
        name="generate_mongo_query",
        description=(
            "Traduce una consulta en lenguaje natural a un MongoDB Aggregation Pipeline "
            "de solo lectura. No ejecuta la query; solo la genera y la retorna."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "text": {
                    "type": "string",
                    "description": "Descripción de la consulta en lenguaje natural",
                },
            },
            "required": ["text"],
        },
    ),
]


@router.get("", response_model=list[McpToolDefinition])
async def list_mcp_tools() -> list[McpToolDefinition]:
    """Retorna el listado de herramientas MCP disponibles en este servicio."""
    return MCP_TOOLS


@router.post("/transcribe_audio")
async def mcp_transcribe_audio(request: TranscriptionRequest) -> dict[str, Any]:
    try:
        transcription, processing_time_ms = await whisper_service.transcribe(
            request.audio_base64
        )
        return {
            "transcription": transcription,
            "processing_time_ms": processing_time_ms,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("mcp_transcribe_audio_error", error=str(e))
        raise HTTPException(status_code=500, detail="Internal AI processing error")


@router.post("/fill_form_from_audio")
async def mcp_fill_form_from_audio(request: FormFillRequest) -> dict[str, Any]:
    try:
        result = await form_fill_service.process(request)
        return result.model_dump()
    except LLMOutputValidationError as e:
        raise HTTPException(status_code=422, detail=f"LLM output invalid: {str(e)}")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("mcp_fill_form_error", error=str(e))
        raise HTTPException(status_code=500, detail="Internal AI processing error")


@router.post("/classify_policy")
async def mcp_classify_policy(
    request: PolicyClassificationRequest,
    mcp_client: BackendMcpClient = Depends(),
) -> dict[str, Any]:
    try:
        result = await policy_classifier.classify(request, mcp_client)
        return result.model_dump()
    except LLMOutputValidationError as e:
        raise HTTPException(status_code=422, detail=f"LLM output invalid: {str(e)}")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("mcp_classify_policy_error", error=str(e))
        raise HTTPException(status_code=500, detail="Internal AI processing error")


@router.post("/generate_mongo_query")
async def mcp_generate_mongo_query(request: ReportRequest) -> dict[str, Any]:
    """
    Genera el pipeline MongoDB sin ejecutarlo.
    A diferencia de /api/ai/reports/generate, este tool MCP solo retorna el pipeline.
    """
    from app.services.reports.text_to_mongo import _PipelineResult
    from app.services.reports.query_sanitizer import sanitize_pipeline
    from app.utils.json_validator import validate_llm_output
    from app.utils.prompt_loader import load_prompt_cached
    from app.config import settings
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

    try:
        prompt = load_prompt_cached("text_to_mongo_prompt.md").replace(
            "{additional_context}", ""
        )
        response = await client.chat.completions.create(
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
        sanitized = sanitize_pipeline(pipeline_result.pipeline)
        return {"collection": pipeline_result.collection, "pipeline": sanitized}
    except LLMOutputValidationError as e:
        raise HTTPException(status_code=422, detail=f"LLM output invalid: {str(e)}")
    except Exception as e:
        logger.error("mcp_generate_mongo_query_error", error=str(e))
        raise HTTPException(status_code=500, detail="Internal AI processing error")
