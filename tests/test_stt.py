import io
import wave
import struct
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.utils.audio_utils import (
    base64_to_bytes,
    bytes_to_base64,
    filter_silence_from_wav,
    compress_audio_for_whisper,
    prepare_audio_for_whisper,
)


# ─── Helpers ──────────────────────────────────────────────────────────────────


def make_wav_bytes(num_frames: int = 8000, amplitude: int = 8000) -> bytes:
    """Genera un archivo WAV PCM 16-bit mono válido en memoria."""
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(8000)
        samples = [amplitude] * num_frames
        raw = struct.pack(f"<{num_frames}h", *samples)
        wav.writeframes(raw)
    return output.getvalue()


def make_silent_wav_bytes(num_frames: int = 8000) -> bytes:
    """Genera un WAV completamente silencioso (amplitud 0)."""
    return make_wav_bytes(num_frames=num_frames, amplitude=0)


def make_mock_whisper_response(text: str) -> str:
    return text


# ─── audio_utils unit tests ───────────────────────────────────────────────────


def test_base64_roundtrip():
    original = b"hello audio bytes"
    encoded = bytes_to_base64(original)
    decoded = base64_to_bytes(encoded)
    assert decoded == original


def test_base64_strips_data_uri_prefix():
    import base64

    raw = b"audio content"
    b64 = base64.b64encode(raw).decode()
    with_prefix = f"data:audio/wav;base64,{b64}"
    result = base64_to_bytes(with_prefix)
    assert result == raw


def test_compress_audio_accepts_small_file():
    small_audio = b"x" * (1024 * 1024)  # 1 MB
    result = compress_audio_for_whisper(small_audio)
    assert result == small_audio


def test_compress_audio_rejects_oversized_file():
    oversized = b"x" * (25 * 1024 * 1024 + 1)  # 25 MB + 1 byte
    with pytest.raises(ValueError, match="supera el límite"):
        compress_audio_for_whisper(oversized)


def test_compress_audio_accepts_exactly_24mb():
    exactly_24mb = b"x" * (24 * 1024 * 1024)
    result = compress_audio_for_whisper(exactly_24mb)
    assert result == exactly_24mb


def test_filter_silence_returns_original_for_non_wav():
    non_wav = b"this is not a wav file at all"
    result = filter_silence_from_wav(non_wav)
    assert result == non_wav


def test_filter_silence_valid_wav_with_audio():
    wav_bytes = make_wav_bytes(amplitude=10000)
    result = filter_silence_from_wav(wav_bytes)
    # El resultado debe seguir siendo un WAV válido
    assert result[:4] == b"RIFF"


def test_filter_silence_silent_wav_returns_original():
    """Un WAV completamente silencioso retorna el original sin crash."""
    silent_wav = make_silent_wav_bytes()
    result = filter_silence_from_wav(silent_wav)
    # No debe lanzar excepción; puede retornar original o vacío
    assert isinstance(result, bytes)
    assert len(result) > 0


def test_prepare_audio_for_whisper_full_pipeline():
    """Pipeline completo: base64 → filtro de silencio → validación de tamaño."""
    import base64

    wav_bytes = make_wav_bytes(amplitude=5000)
    b64 = base64.b64encode(wav_bytes).decode()
    result = prepare_audio_for_whisper(b64)
    assert isinstance(result, bytes)
    assert len(result) > 0


# ─── WhisperService integration tests ────────────────────────────────────────


@pytest.mark.asyncio
@patch("app.services.stt.whisper_service._client")
async def test_whisper_transcribe_happy_path(mock_openai_client):
    """Transcripción exitosa retorna texto y tiempo de procesamiento."""
    mock_openai_client.audio.transcriptions.create = AsyncMock(
        return_value="El medidor marca trescientos cuarenta"
    )

    from app.services.stt import whisper_service

    with patch(
        "app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake_wav"
    ):
        transcription, elapsed_ms = await whisper_service.transcribe("dGVzdA==")

    assert transcription == "El medidor marca trescientos cuarenta"
    assert elapsed_ms >= 0


@pytest.mark.asyncio
@patch("app.services.stt.whisper_service._client")
async def test_whisper_transcribe_strips_whitespace(mock_openai_client):
    """La transcripción retornada no tiene espacios al inicio/fin."""
    mock_openai_client.audio.transcriptions.create = AsyncMock(
        return_value="  texto con espacios  \n"
    )

    from app.services.stt import whisper_service

    with patch(
        "app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake_wav"
    ):
        transcription, _ = await whisper_service.transcribe("dGVzdA==")

    assert transcription == "texto con espacios"


@pytest.mark.asyncio
@patch("app.services.stt.whisper_service._client")
async def test_whisper_called_with_spanish_language(mock_openai_client):
    """Verifica que Whisper es invocado con language='es'."""
    mock_openai_client.audio.transcriptions.create = AsyncMock(return_value="texto")

    from app.services.stt import whisper_service

    with patch(
        "app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake_wav"
    ):
        await whisper_service.transcribe("dGVzdA==")

    call_kwargs = mock_openai_client.audio.transcriptions.create.call_args.kwargs
    assert call_kwargs.get("language") == "es"


@pytest.mark.asyncio
@patch("app.services.stt.whisper_service._client")
async def test_whisper_called_with_text_response_format(mock_openai_client):
    """Verifica que se solicita response_format='text'."""
    mock_openai_client.audio.transcriptions.create = AsyncMock(return_value="texto")

    from app.services.stt import whisper_service

    with patch(
        "app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake_wav"
    ):
        await whisper_service.transcribe("dGVzdA==")

    call_kwargs = mock_openai_client.audio.transcriptions.create.call_args.kwargs
    assert call_kwargs.get("response_format") == "text"


@pytest.mark.asyncio
async def test_whisper_rejects_oversized_audio():
    """Audio mayor a 24MB debe lanzar ValueError antes de llamar a Whisper."""
    import base64

    oversized = b"x" * (25 * 1024 * 1024 + 1)
    b64 = base64.b64encode(oversized).decode()

    from app.services.stt import whisper_service

    with pytest.raises(ValueError, match="supera el límite"):
        await whisper_service.transcribe(b64)


@pytest.mark.asyncio
@patch("app.services.stt.whisper_service._client")
async def test_whisper_transcribe_empty_audio_returns_empty_string(mock_openai_client):
    """Whisper puede retornar cadena vacía para audio sin contenido de voz."""
    mock_openai_client.audio.transcriptions.create = AsyncMock(return_value="")

    from app.services.stt import whisper_service

    with patch(
        "app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake_wav"
    ):
        transcription, elapsed_ms = await whisper_service.transcribe("dGVzdA==")

    assert transcription == ""
    assert elapsed_ms >= 0
