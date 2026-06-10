import structlog
from fastapi import FastAPI

from app.routers import (
    voice,
    policy_classifier,
    reports,
    diagram,
    mcp_server,
    ml_predictions,
)

logger = structlog.get_logger(__name__)

app = FastAPI(
    title="bpm-ai-service",
    description="FlowGov — Orquestador IA: STT, Form Fill, Policy Classifier, Text-to-Mongo, Diagram Builder",
    version="2.0.0",
    docs_url="/api/ai/docs",
    openapi_url="/api/ai/openapi.json",
    redoc_url="/api/ai/redoc",
)

app.include_router(voice.router)
app.include_router(policy_classifier.router)
app.include_router(reports.router)
app.include_router(diagram.router)
app.include_router(mcp_server.router)
app.include_router(ml_predictions.router)


@app.get("/api/ai/health", tags=["health"])
async def health_check() -> dict:
    return {"status": "ok", "service": "bpm-ai-service", "version": "2.0.0"}
