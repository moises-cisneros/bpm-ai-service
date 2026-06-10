import structlog
from fastapi import APIRouter, HTTPException, Depends

from app.models.diagram_models import DiagramCommandRequest, DiagramCommandResponse
from app.services.diagram import diagram_intent_service
from app.services.mcp_client.backend_mcp_client import (
    BackendMcpClient,
    BackendMcpClientError,
)
from app.utils.harness_client import HarnessClient
from app.utils.json_validator import LLMOutputValidationError

router = APIRouter(prefix="/api/ai/diagram", tags=["diagram"])
logger = structlog.get_logger(__name__)


@router.post("/execute-command", response_model=DiagramCommandResponse)
async def execute_diagram_command(
    request: DiagramCommandRequest,
    harness: HarnessClient = Depends(),
    mcp_client: BackendMcpClient = Depends(),
) -> DiagramCommandResponse:
    if not harness.is_enabled("ff_ai_voice_diagram_builder"):
        raise HTTPException(
            status_code=501, detail="Feature ff_ai_voice_diagram_builder is disabled"
        )

    try:
        result = await diagram_intent_service.execute_command(request, mcp_client)
        return result
    except LLMOutputValidationError as e:
        raise HTTPException(status_code=422, detail=f"LLM output invalid: {str(e)}")
    except BackendMcpClientError as e:
        logger.error("backend_mcp_error_in_diagram", error=str(e))
        raise HTTPException(status_code=502, detail=f"Backend service error: {str(e)}")
    except Exception as e:
        logger.error("error_in_execute_diagram_command", error=str(e))
        raise HTTPException(status_code=500, detail="Internal AI processing error")
