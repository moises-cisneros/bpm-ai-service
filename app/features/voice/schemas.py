from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class FormField(StrictModel):
    field_id: str = Field(alias="fieldId")
    label: str
    field_type: Literal["TEXT", "NUMBER", "DATE", "BOOLEAN", "SELECT", "IMAGE", "SIGNATURE"] = Field(alias="fieldType")
    required: bool = False
    options: list[str] = Field(default_factory=list)


class FormFillRequest(StrictModel):
    audio_base64: str = Field(..., description="Audio codificado en base64")
    form_schema: list[FormField] = Field(alias="formSchema")
    policy_id: str = Field(alias="policyId")
    node_id: str = Field(alias="nodeId")


class ExtractedField(StrictModel):
    field_id: str = Field(alias="fieldId")
    extracted_value: str | int | float | bool | None = Field(alias="extractedValue")
    confidence: float = Field(ge=0.0, le=1.0)


class FormFillResponse(StrictModel):
    raw_transcription: str = Field(alias="rawTranscription")
    fields: list[ExtractedField]
    processing_time_ms: int = Field(alias="processingTimeMs")
