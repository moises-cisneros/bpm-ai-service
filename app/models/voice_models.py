from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Literal


class FormField(BaseModel):
    field_id: str
    label: str
    field_type: Literal[
        "TEXT", "NUMBER", "DATE", "BOOLEAN", "SELECT", "IMAGE", "SIGNATURE"
    ]
    required: bool = False
    options: list[str] = Field(default_factory=list)


class TranscriptionRequest(BaseModel):
    audio_base64: str = Field(..., description="Audio codificado en base64")


class TranscriptionResult(BaseModel):
    transcription: str
    processing_time_ms: int


class FormFillRequest(BaseModel):
    audio_base64: str = Field(..., description="Audio codificado en base64")
    form_schema: list[FormField]
    policy_id: str
    node_id: str


class ExtractedField(BaseModel):
    field_id: str
    extracted_value: str | int | float | bool | None
    confidence: float = Field(ge=0.0, le=1.0)


class FormFillResponse(BaseModel):
    raw_transcription: str
    fields: list[ExtractedField]
    processing_time_ms: int
