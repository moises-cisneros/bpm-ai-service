import structlog
from fastapi import APIRouter, HTTPException, Depends

from app.models.report_models import ReportRequest, MongoQueryResult
from app.services.mcp_client.backend_mcp_client import (
    BackendMcpClient,
    BackendMcpClientError,
)
from app.services.reports import text_to_mongo
from app.services.reports.query_sanitizer import QuerySanitizationError
from app.utils.harness_client import HarnessClient
from app.utils.json_validator import LLMOutputValidationError

router = APIRouter(prefix="/api/ai/reports", tags=["reports"])
logger = structlog.get_logger(__name__)


@router.post("/generate", response_model=MongoQueryResult)
async def generate_report(
    request: ReportRequest,
    harness: HarnessClient = Depends(),
    mcp_client: BackendMcpClient = Depends(),
) -> MongoQueryResult:
    if not harness.is_enabled("ff_ai_natural_language_reports"):
        raise HTTPException(
            status_code=501, detail="Feature ff_ai_natural_language_reports is disabled"
        )

    try:
        result = await text_to_mongo.generate_and_execute(request, mcp_client)
        return result
    except QuerySanitizationError as e:
        logger.warning("pipeline_sanitization_failed", error=str(e))
        raise HTTPException(
            status_code=422, detail=f"Generated pipeline is unsafe: {str(e)}"
        )
    except LLMOutputValidationError as e:
        raise HTTPException(status_code=422, detail=f"LLM output invalid: {str(e)}")
    except BackendMcpClientError as e:
        logger.error("backend_mcp_error_in_reports", error=str(e))
        raise HTTPException(status_code=502, detail=f"Backend service error: {str(e)}")
    except Exception as e:
        logger.error("error_in_generate_report_endpoint", error=str(e))
        raise HTTPException(status_code=500, detail="Internal AI processing error")
