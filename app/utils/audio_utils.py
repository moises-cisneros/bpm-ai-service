import base64
import io
import wave
import struct
import math


def base64_to_bytes(audio_base64: str) -> bytes:
    """Decodifica audio de base64 a bytes."""
    # Remover prefijo de data URI si está presente
    if "," in audio_base64:
        audio_base64 = audio_base64.split(",", 1)[1]
    return base64.b64decode(audio_base64)


def bytes_to_base64(audio_bytes: bytes) -> str:
    """Codifica bytes de audio a base64."""
    return base64.b64encode(audio_bytes).decode("utf-8")


def calculate_rms(samples: list[float]) -> float:
    """Calcula el nivel RMS (Root Mean Square) de una señal de audio."""
    if not samples:
        return 0.0
    mean_square = sum(s**2 for s in samples) / len(samples)
    return math.sqrt(mean_square)


def rms_to_db(rms: float) -> float:
    """Convierte RMS a decibeles."""
    if rms <= 0:
        return -float("inf")
    return 20 * math.log10(rms)


def filter_silence_from_wav(
    audio_bytes: bytes, silence_threshold_db: float = -40.0
) -> bytes:
    """
    Filtra segmentos de silencio de un archivo WAV.
    Retorna el audio con silencio eliminado al inicio y al final.
    Si el audio no es WAV o está mal formado, retorna el original sin modificar.
    """
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wav_file:
            n_channels = wav_file.getnchannels()
            sampwidth = wav_file.getsampwidth()
            framerate = wav_file.getframerate()
            n_frames = wav_file.getnframes()
            raw_frames = wav_file.readframes(n_frames)

        if sampwidth != 2:
            # Solo procesamos 16-bit PCM; retornar original para otros formatos
            return audio_bytes

        # Convertir bytes a muestras de 16-bit
        samples = list(struct.unpack(f"<{len(raw_frames) // 2}h", raw_frames))
        # Normalizar a rango [-1, 1]
        normalized = [s / 32768.0 for s in samples]

        # Calcular RMS por ventanas de 10ms
        window_size = int(framerate * 0.01) * n_channels
        if window_size == 0:
            return audio_bytes

        windows = [
            normalized[i : i + window_size]
            for i in range(0, len(normalized), window_size)
        ]
        window_rms_db = [rms_to_db(calculate_rms(w)) for w in windows]

        # Encontrar inicio y fin sin silencio
        start_idx = 0
        end_idx = len(windows)

        for i, db in enumerate(window_rms_db):
            if db > silence_threshold_db:
                start_idx = i
                break

        for i in range(len(window_rms_db) - 1, -1, -1):
            if window_rms_db[i] > silence_threshold_db:
                end_idx = i + 1
                break

        # Reconstruir audio sin silencio
        trimmed_samples = []
        for i in range(start_idx, end_idx):
            trimmed_samples.extend(windows[i])

        if not trimmed_samples:
            return audio_bytes

        # Convertir de vuelta a bytes
        trimmed_raw = struct.pack(
            f"<{len(trimmed_samples)}h", *[int(s * 32767) for s in trimmed_samples]
        )

        output = io.BytesIO()
        with wave.open(output, "wb") as out_wav:
            out_wav.setnchannels(n_channels)
            out_wav.setsampwidth(sampwidth)
            out_wav.setframerate(framerate)
            out_wav.writeframes(trimmed_raw)

        return output.getvalue()

    except Exception:
        # En caso de error, retornar el audio original sin modificar
        return audio_bytes


def compress_audio_for_whisper(audio_bytes: bytes, max_size_mb: float = 24.0) -> bytes:
    """
    Verifica que el audio no supere el límite de Whisper (25MB).
    Si supera el límite, lanza ValueError. En este punto se debería
    implementar compresión real (ej. con ffmpeg); aquí validamos el tamaño.
    """
    max_bytes = int(max_size_mb * 1024 * 1024)
    if len(audio_bytes) > max_bytes:
        raise ValueError(
            f"El archivo de audio ({len(audio_bytes) / 1024 / 1024:.1f}MB) "
            f"supera el límite de {max_size_mb}MB permitido por Whisper."
        )
    return audio_bytes


def prepare_audio_for_whisper(audio_base64: str) -> bytes:
    """
    Pipeline completo de preparación de audio antes de enviar a Whisper:
    1. Decodifica base64
    2. Filtra silencio
    3. Valida tamaño
    """
    audio_bytes = base64_to_bytes(audio_base64)
    audio_bytes = filter_silence_from_wav(audio_bytes)
    audio_bytes = compress_audio_for_whisper(audio_bytes)
    return audio_bytes
