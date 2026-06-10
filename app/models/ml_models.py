from __future__ import annotations
from enum import Enum
from pydantic import BaseModel, Field


class RiskLevel(str, Enum):
    LOW = "BAJO"
    MEDIUM = "MEDIO"
    HIGH = "ALTO"


class DelayRiskPrediction(BaseModel):
    process_instance_id: str
    risk_level: RiskLevel
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str | None = None


class PriorityScorePrediction(BaseModel):
    process_instance_id: str
    priority_score: float = Field(ge=0.0, le=100.0)
    recommended_action: str | None = None


class AnomalyPrediction(BaseModel):
    process_instance_id: str
    is_anomalous: bool
    anomaly_score: float = Field(ge=0.0, le=1.0)
    detected_deviations: list[str] = Field(default_factory=list)


class MLPredictionResponse(BaseModel):
    process_instance_id: str
    delay_risk: DelayRiskPrediction | None = None
    priority: PriorityScorePrediction | None = None
    anomaly: AnomalyPrediction | None = None


class MLPredictionRequest(BaseModel):
    process_instance_id: str
    policy_id: str | None = None
    # Add other contextual data that might be sent to the endpoint
