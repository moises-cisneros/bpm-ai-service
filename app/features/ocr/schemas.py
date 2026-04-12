from pydantic import BaseModel, ConfigDict


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OcrSemanticFields(StrictModel):
    structured_fields: dict[str, str]


class OcrResult(StrictModel):
    raw_text: str
    structured_fields: dict[str, str]
    confidence: float
