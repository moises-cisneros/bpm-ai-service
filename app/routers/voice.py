import structlog
from fastapi import APIRouter, HTTPException, Depends

from app.models.voice_models import (
    TranscriptionRequest,
    TranscriptionResult,
    FormFillRequest,
    FormFillResponse,
)
from app.services.stt import whisper_service
from app.services.form_fill import form_fill_service
from app.utils.harness_client import HarnessClient
from app.utils.json_validator import LLMOutputValidationError

router = APIRouter(prefix="/api/ai/voice", tags=["voice"])
logger = structlog.get_logger(__name__)


@router.post("/transcribe", response_model=TranscriptionResult)
async def transcribe_audio(
    request: TranscriptionRequest,
    harness: HarnessClient = Depends(),
) -> TranscriptionResult:
    if not harness.is_enabled("ff_ai_voice_form_fill"):
        raise HTTPException(
            status_code=501, detail="Feature ff_ai_voice_form_fill is disabled"
        )

    try:
        transcription, processing_time_ms = await whisper_service.transcribe(
            request.audio_base64
        )
        return TranscriptionResult(
            transcription=transcription,
            processing_time_ms=processing_time_ms,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("error_in_transcribe_endpoint", error=str(e))
        raise HTTPException(status_code=500, detail="Internal AI processing error")


@router.post("/form-fill", response_model=FormFillResponse)
async def form_fill_endpoint(
    request: FormFillRequest,
    harness: HarnessClient = Depends(),
) -> FormFillResponse:
    if not harness.is_enabled("ff_ai_voice_form_fill"):
        raise HTTPException(
            status_code=501, detail="Feature ff_ai_voice_form_fill is disabled"
        )

    try:
        result = await form_fill_service.process(request)
        return result
    except LLMOutputValidationError as e:
        raise HTTPException(status_code=422, detail=f"LLM output invalid: {str(e)}")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("error_in_form_fill_endpoint", error=str(e))
        raise HTTPException(status_code=500, detail="Internal AI processing error")
