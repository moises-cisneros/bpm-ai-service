import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, MagicMock, patch

from app.main import app
from app.models.ml_models import MLPredictionRequest


@pytest.fixture
def mock_harness():
    mock = MagicMock()
    mock.is_enabled.return_value = True
    return mock


@pytest.fixture
def mock_backend_mcp_client():
    mock = MagicMock()
    mock._call = AsyncMock()
    return mock


@pytest.fixture
async def async_client(mock_harness, mock_backend_mcp_client):
    from app.utils.harness_client import HarnessClient
    from app.services.mcp_client.backend_mcp_client import BackendMcpClient

    app.dependency_overrides[HarnessClient] = lambda: mock_harness
    app.dependency_overrides[BackendMcpClient] = lambda: mock_backend_mcp_client

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_predict_risk(mock_harness, mock_backend_mcp_client, async_client):
    req = MLPredictionRequest(process_instance_id="proc-123", policy_id="pol-1")
    response = await async_client.post("/api/ai/ml/predict-risk", json=req.model_dump())

    assert response.status_code == 200
    data = response.json()
    assert data["process_instance_id"] == "proc-123"
    assert "risk_level" in data
    assert "confidence" in data


@pytest.mark.asyncio
async def test_priority_score(mock_harness, mock_backend_mcp_client, async_client):
    req = MLPredictionRequest(process_instance_id="proc-123", policy_id="pol-1")
    payload = req.model_dump()
    payload["is_vip_client"] = True

    response = await async_client.post("/api/ai/ml/priority-score", json=payload)

    assert response.status_code == 200
    data = response.json()
    assert data["process_instance_id"] == "proc-123"
    assert "priority_score" in data
    assert data["priority_score"] >= 50.0


@pytest.mark.asyncio
async def test_detect_anomaly(mock_harness, mock_backend_mcp_client, async_client):
    req = MLPredictionRequest(process_instance_id="proc-123", policy_id="pol-1")
    response = await async_client.post(
        "/api/ai/ml/detect-anomaly", json=req.model_dump()
    )

    assert response.status_code == 200
    data = response.json()
    assert data["process_instance_id"] == "proc-123"
    assert "is_anomalous" in data
