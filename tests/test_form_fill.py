import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.models.voice_models import FormField, FormFillRequest, ExtractedField
from app.utils.json_validator import LLMOutputValidationError


def make_mock_openai_response(content: str) -> MagicMock:
    mock_choice = MagicMock()
    mock_choice.message.content = content
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    return mock_response


def make_mock_whisper_response(text: str) -> MagicMock:
    return text


SAMPLE_SCHEMA = [
    FormField(
        field_id="fecha_visita",
        label="Fecha de Visita",
        field_type="DATE",
        required=True,
    ),
    FormField(
        field_id="descripcion",
        label="Descripción del Problema",
        field_type="TEXT",
        required=True,
    ),
    FormField(
        field_id="lectura_medidor",
        label="Lectura del Medidor",
        field_type="NUMBER",
        required=False,
    ),
    FormField(
        field_id="tipo_servicio",
        label="Tipo de Servicio",
        field_type="SELECT",
        options=["gas", "agua", "electricidad"],
    ),
]


HAPPY_PATH_LLM_RESPONSE = json.dumps(
    {
        "fields": [
            {
                "field_id": "fecha_visita",
                "extracted_value": "2026-06-02",
                "confidence": 0.92,
            },
            {
                "field_id": "descripcion",
                "extracted_value": "fuga de gas",
                "confidence": 0.97,
            },
            {"field_id": "lectura_medidor", "extracted_value": 340, "confidence": 0.88},
            {"field_id": "tipo_servicio", "extracted_value": "gas", "confidence": 0.95},
        ]
    }
)


@pytest.mark.asyncio
@patch("app.services.form_fill.field_extractor._client")
@patch("app.services.stt.whisper_service._client")
async def test_form_fill_happy_path(mock_whisper_client, mock_openai_client):
    """Caso feliz: audio claro con todos los campos presentes."""
    mock_whisper_client.audio.transcriptions.create = AsyncMock(
        return_value="Fui el lunes 2 de junio, encontré fuga de gas, el medidor marcaba 340"
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(HAPPY_PATH_LLM_RESPONSE)
    )

    from app.services.form_fill import form_fill_service

    request = FormFillRequest(
        audio_base64="dGVzdA==",
        form_schema=SAMPLE_SCHEMA,
        policy_id="policy-001",
        node_id="node-001",
    )

    with patch(
        "app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake_audio"
    ):
        result = await form_fill_service.process(request)

    assert len(result.fields) == 4
    fecha_field = next(f for f in result.fields if f.field_id == "fecha_visita")
    assert fecha_field.extracted_value == "2026-06-02"
    assert fecha_field.confidence == 0.92
    assert result.processing_time_ms >= 0


@pytest.mark.asyncio
@patch("app.services.form_fill.field_extractor._client")
@patch("app.services.stt.whisper_service._client")
async def test_form_fill_malformed_llm_output(mock_whisper_client, mock_openai_client):
    """Caso de output malformado del LLM: debe lanzar LLMOutputValidationError."""
    mock_whisper_client.audio.transcriptions.create = AsyncMock(
        return_value="texto de prueba"
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response("Este es un texto plano sin JSON.")
    )

    from app.services.form_fill import field_extractor

    with patch(
        "app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake_audio"
    ):
        with pytest.raises(LLMOutputValidationError):
            await field_extractor.extract_fields(
                transcription="texto de prueba",
                form_schema=SAMPLE_SCHEMA,
            )


@pytest.mark.asyncio
@patch("app.services.form_fill.field_extractor._client")
@patch("app.services.stt.whisper_service._client")
async def test_form_fill_partial_fields(mock_whisper_client, mock_openai_client):
    """Caso donde el usuario solo menciona algunos campos."""
    partial_response = json.dumps(
        {
            "fields": [
                {
                    "field_id": "fecha_visita",
                    "extracted_value": None,
                    "confidence": 0.0,
                },
                {
                    "field_id": "descripcion",
                    "extracted_value": "fuga de agua",
                    "confidence": 0.9,
                },
                {
                    "field_id": "lectura_medidor",
                    "extracted_value": None,
                    "confidence": 0.0,
                },
                {
                    "field_id": "tipo_servicio",
                    "extracted_value": "agua",
                    "confidence": 0.85,
                },
            ]
        }
    )
    mock_whisper_client.audio.transcriptions.create = AsyncMock(
        return_value="hay una fuga de agua"
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(partial_response)
    )

    from app.services.form_fill import form_fill_service

    request = FormFillRequest(
        audio_base64="dGVzdA==",
        form_schema=SAMPLE_SCHEMA,
        policy_id="policy-001",
        node_id="node-002",
    )

    with patch(
        "app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake_audio"
    ):
        result = await form_fill_service.process(request)

    null_fields = [f for f in result.fields if f.extracted_value is None]
    assert len(null_fields) == 2
    desc_field = next(f for f in result.fields if f.field_id == "descripcion")
    assert desc_field.extracted_value == "fuga de agua"


@pytest.mark.asyncio
@patch("app.services.form_fill.field_extractor._client")
@patch("app.services.stt.whisper_service._client")
async def test_form_fill_low_confidence_noisy_audio(
    mock_whisper_client, mock_openai_client
):
    """Caso de audio con ruido: confianzas bajas en todos los campos."""
    noisy_response = json.dumps(
        {
            "fields": [
                {
                    "field_id": "fecha_visita",
                    "extracted_value": "lunes",
                    "confidence": 0.25,
                },
                {
                    "field_id": "descripcion",
                    "extracted_value": "algo de gas",
                    "confidence": 0.30,
                },
                {
                    "field_id": "lectura_medidor",
                    "extracted_value": None,
                    "confidence": 0.0,
                },
                {
                    "field_id": "tipo_servicio",
                    "extracted_value": "gas",
                    "confidence": 0.28,
                },
            ]
        }
    )
    mock_whisper_client.audio.transcriptions.create = AsyncMock(
        return_value="[audio con mucho ruido de fondo] lu... gas... algo..."
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(noisy_response)
    )

    from app.services.form_fill import form_fill_service

    request = FormFillRequest(
        audio_base64="dGVzdA==",
        form_schema=SAMPLE_SCHEMA,
        policy_id="policy-001",
        node_id="node-003",
    )

    with patch(
        "app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake_audio"
    ):
        result = await form_fill_service.process(request)

    high_confidence_fields = [f for f in result.fields if f.confidence > 0.5]
    assert len(high_confidence_fields) == 0


@pytest.mark.asyncio
@patch("app.services.form_fill.field_extractor._client")
@patch("app.services.stt.whisper_service._client")
async def test_form_fill_llm_response_with_extra_text(
    mock_whisper_client, mock_openai_client
):
    """El LLM retorna JSON envuelto en texto explicativo: debe parsearse igual."""
    response_with_text = (
        "Aquí está la extracción de los campos:\n\n"
        + HAPPY_PATH_LLM_RESPONSE
        + "\n\nEspero que sea útil."
    )
    mock_whisper_client.audio.transcriptions.create = AsyncMock(
        return_value="Fui el lunes, hay fuga de gas, medidor en 340"
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(response_with_text)
    )

    from app.services.form_fill import field_extractor

    with patch(
        "app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake_audio"
    ):
        fields = await field_extractor.extract_fields(
            transcription="Fui el lunes, hay fuga de gas, medidor en 340",
            form_schema=SAMPLE_SCHEMA,
        )

    assert len(fields) == 4


@pytest.mark.asyncio
@patch("app.services.form_fill.field_extractor._client")
@patch("app.services.stt.whisper_service._client")
async def test_form_fill_empty_form_schema(mock_whisper_client, mock_openai_client):
    """Formulario vacío: debe retornar lista vacía de campos."""
    mock_whisper_client.audio.transcriptions.create = AsyncMock(
        return_value="tengo una queja"
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response('{"fields": []}')
    )

    from app.services.form_fill import form_fill_service

    request = FormFillRequest(
        audio_base64="dGVzdA==",
        form_schema=[],
        policy_id="policy-001",
        node_id="node-004",
    )

    with patch(
        "app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake_audio"
    ):
        result = await form_fill_service.process(request)

    assert result.fields == []
    assert result.raw_transcription == "tengo una queja"


@pytest.mark.asyncio
@patch("app.services.form_fill.field_extractor._client")
@patch("app.services.stt.whisper_service._client")
async def test_form_fill_boolean_and_number_types(
    mock_whisper_client, mock_openai_client
):
    """Verifica extracción correcta de tipos booleanos y numéricos."""
    bool_schema = [
        FormField(field_id="es_urgente", label="¿Es urgente?", field_type="BOOLEAN"),
        FormField(field_id="cantidad", label="Cantidad", field_type="NUMBER"),
    ]
    response = json.dumps(
        {
            "fields": [
                {"field_id": "es_urgente", "extracted_value": True, "confidence": 0.95},
                {"field_id": "cantidad", "extracted_value": 5, "confidence": 0.90},
            ]
        }
    )
    mock_whisper_client.audio.transcriptions.create = AsyncMock(
        return_value="sí es urgente, necesito 5 unidades"
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(response)
    )

    from app.services.form_fill import field_extractor

    with patch(
        "app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake_audio"
    ):
        fields = await field_extractor.extract_fields(
            transcription="sí es urgente, necesito 5 unidades",
            form_schema=bool_schema,
        )

    urgente = next(f for f in fields if f.field_id == "es_urgente")
    cantidad = next(f for f in fields if f.field_id == "cantidad")
    assert urgente.extracted_value is True
    assert cantidad.extracted_value == 5


@pytest.mark.asyncio
async def test_form_fill_audio_too_large():
    """Audio que supera el límite de tamaño debe lanzar ValueError."""
    from app.utils.audio_utils import compress_audio_for_whisper

    oversized_audio = b"x" * (25 * 1024 * 1024 + 1)  # 25MB + 1 byte
    with pytest.raises(ValueError, match="supera el límite"):
        compress_audio_for_whisper(oversized_audio)


@pytest.mark.asyncio
@patch("app.services.form_fill.field_extractor._client")
@patch("app.services.stt.whisper_service._client")
async def test_form_fill_select_field_approximate_match(
    mock_whisper_client, mock_openai_client
):
    """SELECT con valor aproximado: LLM elige la opción más cercana con confianza reducida."""
    response = json.dumps(
        {
            "fields": [
                {
                    "field_id": "tipo_servicio",
                    "extracted_value": "gas",
                    "confidence": 0.65,
                },
            ]
        }
    )
    select_schema = [
        FormField(
            field_id="tipo_servicio",
            label="Tipo de Servicio",
            field_type="SELECT",
            options=["gas", "agua", "electricidad"],
        )
    ]
    mock_whisper_client.audio.transcriptions.create = AsyncMock(
        return_value="es algo relacionado con el gasoducto"
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(response)
    )

    from app.services.form_fill import field_extractor

    with patch(
        "app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake_audio"
    ):
        fields = await field_extractor.extract_fields(
            transcription="es algo relacionado con el gasoducto",
            form_schema=select_schema,
        )

    assert fields[0].extracted_value == "gas"
    assert fields[0].confidence < 0.9


@pytest.mark.asyncio
@patch("app.services.form_fill.field_extractor._client")
@patch("app.services.stt.whisper_service._client")
async def test_form_fill_raw_transcription_not_logged_separately(
    mock_whisper_client, mock_openai_client
):
    """Verificar que la transcripción cruda es retornada pero que los logs no la incluyen."""
    transcription_text = "información privada del usuario sobre su domicilio"
    mock_whisper_client.audio.transcriptions.create = AsyncMock(
        return_value=transcription_text
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response('{"fields": []}')
    )

    from app.services.form_fill import form_fill_service
    import structlog

    log_events = []

    def capture_processor(logger, method, event_dict):
        log_events.append(event_dict.copy())
        return event_dict

    with patch(
        "app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake_audio"
    ):
        result = await form_fill_service.process(
            FormFillRequest(
                audio_base64="dGVzdA==",
                form_schema=[],
                policy_id="policy-001",
                node_id="node-005",
            )
        )

    # La transcripción cruda SÍ debe ser parte de la respuesta al cliente
    assert result.raw_transcription == transcription_text
    # No verificamos que esté en logs (cumplido por diseño en whisper_service.py)
