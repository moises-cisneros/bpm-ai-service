import asyncio
import structlog
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks

from app.models.ml_models import (
    MLPredictionRequest,
    DelayRiskPrediction,
    PriorityScorePrediction,
    AnomalyPrediction,
    MLPredictionResponse,
)
from app.services.ml_engine.delay_risk_model import delay_risk_model
from app.services.ml_engine.priority_scorer import priority_scorer_model
from app.services.ml_engine.anomaly_detector import anomaly_detector_model
from app.services.mcp_client.backend_mcp_client import BackendMcpClient
from app.utils.harness_client import HarnessClient

router = APIRouter(prefix="/api/ai/ml", tags=["ml_predictions"])
logger = structlog.get_logger(__name__)


async def _save_prediction_to_backend(
    mcp_client: BackendMcpClient, prediction: MLPredictionResponse
):
    try:
        # Aquí enviaríamos al backend para que inyecte en MongoDB
        # Simulamos una llamada asíncrona genérica
        await mcp_client._call(
            "save_ml_prediction", {"prediction": prediction.model_dump()}
        )
        logger.info(
            "ml_prediction_saved", process_instance_id=prediction.process_instance_id
        )
    except Exception as e:
        logger.error("error_saving_ml_prediction", error=str(e))


@router.post("/predict-risk", response_model=DelayRiskPrediction)
async def predict_risk(
    request: MLPredictionRequest,
    background_tasks: BackgroundTasks,
    harness: HarnessClient = Depends(),
    mcp_client: BackendMcpClient = Depends(),
) -> DelayRiskPrediction:
    if not harness.is_enabled("ff_ml_predictive_engine"):
        raise HTTPException(
            status_code=501, detail="Feature ff_ml_predictive_engine is disabled"
        )

    context_data = request.model_dump()
    prediction = await delay_risk_model.predict(
        request.process_instance_id, context_data
    )

    # Save asynchronously
    full_response = MLPredictionResponse(
        process_instance_id=request.process_instance_id, delay_risk=prediction
    )
    background_tasks.add_task(_save_prediction_to_backend, mcp_client, full_response)

    return prediction


@router.post("/priority-score", response_model=PriorityScorePrediction)
async def priority_score(
    request: MLPredictionRequest,
    background_tasks: BackgroundTasks,
    harness: HarnessClient = Depends(),
    mcp_client: BackendMcpClient = Depends(),
) -> PriorityScorePrediction:
    if not harness.is_enabled("ff_ml_predictive_engine"):
        raise HTTPException(
            status_code=501, detail="Feature ff_ml_predictive_engine is disabled"
        )

    context_data = request.model_dump()
    prediction = await priority_scorer_model.predict(
        request.process_instance_id, context_data
    )

    full_response = MLPredictionResponse(
        process_instance_id=request.process_instance_id, priority=prediction
    )
    background_tasks.add_task(_save_prediction_to_backend, mcp_client, full_response)

    return prediction


@router.post("/detect-anomaly", response_model=AnomalyPrediction)
async def detect_anomaly(
    request: MLPredictionRequest,
    background_tasks: BackgroundTasks,
    harness: HarnessClient = Depends(),
    mcp_client: BackendMcpClient = Depends(),
) -> AnomalyPrediction:
    if not harness.is_enabled("ff_ml_predictive_engine"):
        raise HTTPException(
            status_code=501, detail="Feature ff_ml_predictive_engine is disabled"
        )

    # In a real scenario, task_sequence would be fetched via MCP or passed in request
    task_sequence = ["STARTED", "REVIEW", "APPROVED"]
    prediction = await anomaly_detector_model.predict(
        request.process_instance_id, task_sequence
    )

    full_response = MLPredictionResponse(
        process_instance_id=request.process_instance_id, anomaly=prediction
    )
    background_tasks.add_task(_save_prediction_to_backend, mcp_client, full_response)

    return prediction
