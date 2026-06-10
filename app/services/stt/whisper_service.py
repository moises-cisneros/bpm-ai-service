import io
import time

import structlog
from openai import AsyncOpenAI

from app.config import settings
from app.utils.audio_utils import prepare_audio_for_whisper

logger = structlog.get_logger(__name__)

_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)


async def transcribe(audio_base64: str) -> tuple[str, int]:
    """
    Transcribe audio en base64 a texto usando OpenAI Whisper.

    Returns:
        Tupla (transcripción, tiempo_procesamiento_ms).
    """
    start_ms = int(time.monotonic() * 1000)

    audio_bytes = prepare_audio_for_whisper(audio_base64)

    audio_file = io.BytesIO(audio_bytes)
    audio_file.name = "audio.wav"

    response = await _client.audio.transcriptions.create(
        model=settings.WHISPER_MODEL,
        file=audio_file,
        language="es",
        response_format="text",
    )

    elapsed_ms = int(time.monotonic() * 1000) - start_ms

    transcription = str(response).strip()

    logger.info(
        "whisper_transcription_completed",
        processing_time_ms=elapsed_ms,
        transcription_length=len(transcription),
    )

    return transcription, elapsed_ms
