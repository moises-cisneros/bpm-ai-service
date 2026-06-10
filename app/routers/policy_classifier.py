import structlog
from fastapi import APIRouter, HTTPException, Depends

from app.models.policy_models import (
    PolicyClassificationRequest,
    PolicyClassificationResponse,
)
from app.services.mcp_client.backend_mcp_client import (
    BackendMcpClient,
    BackendMcpClientError,
)
from app.services.policy import policy_classifier
from app.utils.harness_client import HarnessClient
from app.utils.json_validator import LLMOutputValidationError

router = APIRouter(prefix="/api/ai", tags=["policy"])
logger = structlog.get_logger(__name__)


@router.post("/classify-policy", response_model=PolicyClassificationResponse)
async def classify_policy_endpoint(
    request: PolicyClassificationRequest,
    harness: HarnessClient = Depends(),
    mcp_client: BackendMcpClient = Depends(),
) -> PolicyClassificationResponse:
    if not harness.is_enabled("ff_ai_auto_policy_assignment"):
        raise HTTPException(
            status_code=501, detail="Feature ff_ai_auto_policy_assignment is disabled"
        )

    try:
        result = await policy_classifier.classify(request, mcp_client)
        return result
    except LLMOutputValidationError as e:
        raise HTTPException(status_code=422, detail=f"LLM output invalid: {str(e)}")
    except BackendMcpClientError as e:
        logger.error("backend_mcp_error_in_classify_policy", error=str(e))
        raise HTTPException(status_code=502, detail=f"Backend service error: {str(e)}")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("error_in_classify_policy_endpoint", error=str(e))
        raise HTTPException(status_code=500, detail="Internal AI processing error")
