from __future__ import annotations
from pydantic import BaseModel, Field


class PolicyClassificationRequest(BaseModel):
    audio_base64: str | None = Field(
        None, description="Audio codificado en base64 (opcional)"
    )
    text: str | None = Field(None, description="Texto de descripción (opcional)")
    policy_id: str | None = None

    def model_post_init(self, __context) -> None:
        if not self.audio_base64 and not self.text:
            raise ValueError("Se requiere al menos audio_base64 o text")


class PolicySummary(BaseModel):
    id: str
    name: str
    description: str


class PolicyClassificationResponse(BaseModel):
    policy_id: str
    policy_name: str
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str
    requires_human_approval: bool
