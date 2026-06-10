import time

import structlog

from app.models.voice_models import FormFillRequest, FormFillResponse
from app.services.stt import whisper_service
from app.services.form_fill import field_extractor

logger = structlog.get_logger(__name__)


async def process(request: FormFillRequest) -> FormFillResponse:
    """
    Orquesta el pipeline completo de Form Fill:
    1. Transcribe el audio con Whisper.
    2. Extrae los campos del formulario con LLM.
    3. Retorna la respuesta estructurada.
    """
    start_ms = int(time.monotonic() * 1000)

    transcription, _ = await whisper_service.transcribe(request.audio_base64)

    extracted_fields = await field_extractor.extract_fields(
        transcription=transcription,
        form_schema=request.form_schema,
    )

    total_ms = int(time.monotonic() * 1000) - start_ms

    confidence_avg = (
        sum(f.confidence for f in extracted_fields) / len(extracted_fields)
        if extracted_fields
        else 0.0
    )

    logger.info(
        "form_fill_completed",
        policy_id=request.policy_id,
        node_id=request.node_id,
        fields_extracted=len(extracted_fields),
        confidence_avg=round(confidence_avg, 3),
        processing_time_ms=total_ms,
    )

    return FormFillResponse(
        raw_transcription=transcription,
        fields=extracted_fields,
        processing_time_ms=total_ms,
    )
