import pytest
from app.models.ml_models import MLPredictionRequest

@pytest.mark.asyncio
async def test_predict_risk(mock_harness, mock_backend_mcp_client, async_client):
    mock_harness.is_enabled.return_value = True
    
    req = MLPredictionRequest(process_instance_id="proc-123", policy_id="pol-1")
    response = await async_client.post("/api/ai/ml/predict-risk", json=req.model_dump())
    
    assert response.status_code == 200
    data = response.json()
    assert data["process_instance_id"] == "proc-123"
    assert "risk_level" in data
    assert "confidence" in data

@pytest.mark.asyncio
async def test_priority_score(mock_harness, mock_backend_mcp_client, async_client):
    mock_harness.is_enabled.return_value = True
    
    req = MLPredictionRequest(process_instance_id="proc-123", policy_id="pol-1")
    # Simulate high priority client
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
    mock_harness.is_enabled.return_value = True
    
    req = MLPredictionRequest(process_instance_id="proc-123", policy_id="pol-1")
    response = await async_client.post("/api/ai/ml/detect-anomaly", json=req.model_dump())
    
    assert response.status_code == 200
    data = response.json()
    assert data["process_instance_id"] == "proc-123"
    assert "is_anomalous" in data
