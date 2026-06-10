from typing import Any

import httpx
import structlog

from app.config import settings
from app.models.policy_models import PolicySummary
from app.models.voice_models import FormField

logger = structlog.get_logger(__name__)

CONFIDENCE_REQUIRES_HUMAN_APPROVAL = 0.8
CONFIDENCE_REQUEST_MORE_INFO = 0.5


class BackendMcpClientError(Exception):
    """Se lanza cuando el BackendMcpClient recibe un error del backend."""
    pass


class BackendMcpClient:
    BASE_URL: str = settings.BACKEND_MCP_BASE_URL
    API_KEY: str = settings.MCP_INTERNAL_API_KEY

    async def get_policies_catalog(
        self, page: int = 0, size: int = 50
    ) -> list[PolicySummary]:
        raw = await self._call("get_policies_catalog", {"page": page, "size": size})
        return [PolicySummary.model_validate(p) for p in raw]

    async def execute_mongo_query(self, pipeline: list[dict]) -> list[dict]:
        return await self._call("execute_mongo_query", {"pipeline": pipeline})

    async def apply_diagram_operation(
        self, policy_id: str, operations: list[dict]
    ) -> dict:
        return await self._call(
            "apply_diagram_operation",
            {"policyId": policy_id, "operations": operations},
        )

    async def get_form_schema(
        self, policy_id: str, node_id: str
    ) -> list[FormField]:
        raw = await self._call(
            "get_form_schema", {"policyId": policy_id, "nodeId": node_id}
        )
        return [FormField.model_validate(f) for f in raw]

    async def save_ml_prediction(self, prediction: dict) -> dict:
        return await self._call("save_ml_prediction", {"prediction": prediction})

    async def _call(self, tool_name: str, params: dict) -> Any:
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.post(
                    f"{self.BASE_URL}/{tool_name}",
                    json=params,
                    headers={"X-MCP-Api-Key": self.API_KEY},
                )
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                logger.error(
                    "backend_mcp_http_error",
                    tool=tool_name,
                    status_code=e.response.status_code,
                    detail=e.response.text[:200],
                )
                raise BackendMcpClientError(
                    f"Backend MCP tool '{tool_name}' returned {e.response.status_code}: "
                    f"{e.response.text[:200]}"
                ) from e
            except httpx.RequestError as e:
                logger.error(
                    "backend_mcp_request_error",
                    tool=tool_name,
                    error=str(e),
                )
                raise BackendMcpClientError(
                    f"Error de conexión al Backend MCP tool '{tool_name}': {str(e)}"
                ) from e
