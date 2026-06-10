import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.models.policy_models import PolicyClassificationRequest, PolicySummary
from app.utils.json_validator import LLMOutputValidationError


def make_mock_openai_response(content: str) -> MagicMock:
    mock_choice = MagicMock()
    mock_choice.message.content = content
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    return mock_response


SAMPLE_CATALOG = [
    PolicySummary(
        id="pol-001",
        name="Instalación de Medidor Nuevo",
        description="Proceso para solicitar e instalar un medidor de gas nuevo en un domicilio.",
    ),
    PolicySummary(
        id="pol-002",
        name="Reparación de Fuga de Gas",
        description="Proceso de atención de emergencias por fuga de gas en domicilios o locales.",
    ),
    PolicySummary(
        id="pol-003",
        name="Lectura y Facturación",
        description="Proceso de lectura periódica del medidor y emisión de factura.",
    ),
]


def make_mcp_client(catalog: list[PolicySummary] = None) -> MagicMock:
    mock = MagicMock()
    mock.get_policies_catalog = AsyncMock(return_value=catalog or SAMPLE_CATALOG)
    return mock


@pytest.mark.asyncio
@patch("app.services.policy.policy_classifier._client")
async def test_policy_classifier_high_confidence(mock_openai_client):
    """Caso feliz: descripción clara con alta confianza."""
    response_json = json.dumps(
        {
            "policy_id": "pol-001",
            "policy_name": "Instalación de Medidor Nuevo",
            "confidence": 0.95,
            "reasoning": "El cliente solicita instalar un medidor nuevo, coincide directamente con la política pol-001.",
        }
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(response_json)
    )
    mcp_client = make_mcp_client()

    from app.services.policy import policy_classifier

    request = PolicyClassificationRequest(
        text="Quiero instalar un medidor nuevo en mi domicilio de la calle Bolívar 123"
    )

    with patch("app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake"):
        result = await policy_classifier.classify(request, mcp_client)

    assert result.policy_id == "pol-001"
    assert result.confidence == 0.95
    assert result.requires_human_approval is False


@pytest.mark.asyncio
@patch("app.services.policy.policy_classifier._client")
async def test_policy_classifier_requires_human_approval(mock_openai_client):
    """Confianza < 0.8 debe marcar requires_human_approval=True."""
    response_json = json.dumps(
        {
            "policy_id": "pol-002",
            "policy_name": "Reparación de Fuga de Gas",
            "confidence": 0.72,
            "reasoning": "El cliente menciona olor a gas, posiblemente relacionado con fuga.",
        }
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(response_json)
    )
    mcp_client = make_mcp_client()

    from app.services.policy import policy_classifier

    request = PolicyClassificationRequest(
        text="hay un olor raro en mi casa, creo que puede ser gas"
    )

    result = await policy_classifier.classify(request, mcp_client)

    assert result.confidence == 0.72
    assert result.requires_human_approval is True


@pytest.mark.asyncio
@patch("app.services.policy.policy_classifier._client")
async def test_policy_classifier_very_low_confidence_ambiguous(mock_openai_client):
    """Confianza < 0.5: descripción muy ambigua."""
    response_json = json.dumps(
        {
            "policy_id": "pol-003",
            "policy_name": "Lectura y Facturación",
            "confidence": 0.38,
            "reasoning": "La descripción es demasiado vaga para asignar una política con certeza.",
        }
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(response_json)
    )
    mcp_client = make_mcp_client()

    from app.services.policy import policy_classifier

    request = PolicyClassificationRequest(text="necesito ayuda con algo de gas")

    result = await policy_classifier.classify(request, mcp_client)

    assert result.confidence < 0.5
    assert result.requires_human_approval is True


@pytest.mark.asyncio
@patch("app.services.policy.policy_classifier._client")
async def test_policy_classifier_malformed_llm_output(mock_openai_client):
    """Output malformado del LLM debe lanzar LLMOutputValidationError."""
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(
            "No puedo determinar la política adecuada."
        )
    )
    mcp_client = make_mcp_client()

    from app.services.policy import policy_classifier

    request = PolicyClassificationRequest(text="quiero hacer un trámite")

    with pytest.raises(LLMOutputValidationError):
        await policy_classifier.classify(request, mcp_client)


@pytest.mark.asyncio
@patch("app.services.policy.policy_classifier._client")
@patch("app.services.stt.whisper_service._client")
async def test_policy_classifier_from_audio(mock_whisper_client, mock_openai_client):
    """Clasificación a partir de audio: debe transcribir primero."""
    mock_whisper_client.audio.transcriptions.create = AsyncMock(
        return_value="quiero instalar un medidor de gas nuevo"
    )
    response_json = json.dumps(
        {
            "policy_id": "pol-001",
            "policy_name": "Instalación de Medidor Nuevo",
            "confidence": 0.91,
            "reasoning": "El cliente solicita instalación de medidor, coincide directamente.",
        }
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(response_json)
    )
    mcp_client = make_mcp_client()

    from app.services.policy import policy_classifier

    request = PolicyClassificationRequest(audio_base64="dGVzdA==")

    with patch("app.utils.audio_utils.prepare_audio_for_whisper", return_value=b"fake"):
        result = await policy_classifier.classify(request, mcp_client)

    assert result.policy_id == "pol-001"
    assert result.confidence == 0.91


@pytest.mark.asyncio
@patch("app.services.policy.policy_classifier._client")
async def test_policy_classifier_exact_boundary_confidence(mock_openai_client):
    """Confianza exactamente en 0.8 NO debe requerir aprobación humana."""
    response_json = json.dumps(
        {
            "policy_id": "pol-002",
            "policy_name": "Reparación de Fuga de Gas",
            "confidence": 0.80,
            "reasoning": "Coincidencia clara con la política de fuga de gas.",
        }
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(response_json)
    )
    mcp_client = make_mcp_client()

    from app.services.policy import policy_classifier

    request = PolicyClassificationRequest(text="hay fuga de gas en mi local")

    result = await policy_classifier.classify(request, mcp_client)

    # confidence == 0.8 → requires_human_approval debe ser False (< 0.8 activa el flag)
    assert result.requires_human_approval is False
