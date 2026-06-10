import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.models.report_models import ReportRequest
from app.services.reports.query_sanitizer import (
    sanitize_pipeline,
    QuerySanitizationError,
)
from app.utils.json_validator import LLMOutputValidationError


def make_mock_openai_response(content: str) -> MagicMock:
    mock_choice = MagicMock()
    mock_choice.message.content = content
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    return mock_response


def make_mcp_client(query_result: list[dict] = None) -> MagicMock:
    mock = MagicMock()
    mock.execute_mongo_query = AsyncMock(return_value=query_result or [])
    return mock


# ─── Query Sanitizer Unit Tests ───────────────────────────────────────────────


def test_sanitizer_allows_valid_read_only_pipeline():
    pipeline = [
        {"$match": {"status": "completed"}},
        {"$group": {"_id": "$department", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 10},
    ]
    result = sanitize_pipeline(pipeline)
    assert result == pipeline


def test_sanitizer_blocks_merge_stage():
    pipeline = [
        {"$match": {"status": "completed"}},
        {"$merge": {"into": "output_collection"}},
    ]
    with pytest.raises(QuerySanitizationError, match="\\$merge"):
        sanitize_pipeline(pipeline)


def test_sanitizer_blocks_out_stage():
    pipeline = [{"$out": "backup_collection"}]
    with pytest.raises(QuerySanitizationError, match="\\$out"):
        sanitize_pipeline(pipeline)


def test_sanitizer_blocks_set_stage():
    pipeline = [{"$set": {"malicious_field": "value"}}]
    with pytest.raises(QuerySanitizationError, match="\\$set"):
        sanitize_pipeline(pipeline)


def test_sanitizer_blocks_unknown_stage():
    pipeline = [{"$unknownOp": {}}]
    with pytest.raises(QuerySanitizationError, match="desconocido"):
        sanitize_pipeline(pipeline)


def test_sanitizer_rejects_non_list_pipeline():
    with pytest.raises(QuerySanitizationError, match="lista"):
        sanitize_pipeline({"$match": {}})


def test_sanitizer_rejects_malformed_stage():
    pipeline = [{"$match": {}, "$group": {}}]
    with pytest.raises(QuerySanitizationError, match="formato inválido"):
        sanitize_pipeline(pipeline)


def test_sanitizer_allows_all_permitted_stages():
    pipeline = [
        {"$match": {}},
        {"$group": {"_id": None}},
        {"$sort": {"_id": 1}},
        {"$project": {"name": 1}},
        {
            "$lookup": {
                "from": "users",
                "localField": "assigned_to",
                "foreignField": "_id",
                "as": "user",
            }
        },
        {"$unwind": "$user"},
        {"$limit": 100},
        {"$skip": 0},
        {"$count": "total"},
        {"$addFields": {"computed": 1}},
    ]
    result = sanitize_pipeline(pipeline)
    assert len(result) == 10


# ─── TextToMongoService Integration Tests ─────────────────────────────────────


@pytest.mark.asyncio
@patch("app.services.reports.text_to_mongo._client")
async def test_text_to_mongo_happy_path(mock_openai_client):
    """Caso feliz: genera pipeline válido y retorna datos."""
    llm_response = json.dumps(
        {
            "collection": "process_instances",
            "pipeline": [
                {
                    "$match": {
                        "department": "Técnico",
                        "created_at": {"$gte": "2026-05-01", "$lte": "2026-05-31"},
                    }
                },
                {"$group": {"_id": "$status", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}},
            ],
        }
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(llm_response)
    )
    mcp_client = make_mcp_client(
        [
            {"_id": "completed", "count": 45},
            {"_id": "in_progress", "count": 12},
        ]
    )

    from app.services.reports import text_to_mongo

    request = ReportRequest(text="Trámites del Dep. Técnico entre 1 y 31 de mayo")
    result = await text_to_mongo.generate_and_execute(request, mcp_client)

    assert result.row_count == 2
    assert result.columns == ["_id", "count"]
    assert len(result.pipeline) == 3


@pytest.mark.asyncio
@patch("app.services.reports.text_to_mongo._client")
async def test_text_to_mongo_sanitization_blocks_merge(mock_openai_client):
    """Pipeline con $merge debe ser bloqueado antes de ejecutarse."""
    malicious_llm_response = json.dumps(
        {
            "collection": "process_instances",
            "pipeline": [
                {"$match": {"status": "completed"}},
                {"$merge": {"into": "process_instances_backup"}},
            ],
        }
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(malicious_llm_response)
    )
    mcp_client = make_mcp_client()

    from app.services.reports import text_to_mongo

    request = ReportRequest(text="copia los datos a otra colección")
    with pytest.raises(QuerySanitizationError):
        await text_to_mongo.generate_and_execute(request, mcp_client)

    # El backend NO debe haber sido llamado
    mcp_client.execute_mongo_query.assert_not_called()


@pytest.mark.asyncio
@patch("app.services.reports.text_to_mongo._client")
async def test_text_to_mongo_empty_result(mock_openai_client):
    """Pipeline válido pero sin resultados: retorna data vacía."""
    llm_response = json.dumps(
        {
            "collection": "process_instances",
            "pipeline": [
                {"$match": {"department": "Inexistente"}},
            ],
        }
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(llm_response)
    )
    mcp_client = make_mcp_client([])

    from app.services.reports import text_to_mongo

    result = await text_to_mongo.generate_and_execute(
        ReportRequest(text="trámites del departamento Inexistente"), mcp_client
    )

    assert result.row_count == 0
    assert result.data == []
    assert result.columns == []


@pytest.mark.asyncio
@patch("app.services.reports.text_to_mongo._client")
async def test_text_to_mongo_malformed_llm_output(mock_openai_client):
    """Output malformado del LLM debe lanzar LLMOutputValidationError."""
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response("No puedo generar el pipeline.")
    )
    mcp_client = make_mcp_client()

    from app.services.reports import text_to_mongo

    with pytest.raises(LLMOutputValidationError):
        await text_to_mongo.generate_and_execute(
            ReportRequest(text="consulta inválida"), mcp_client
        )


@pytest.mark.asyncio
@patch("app.services.reports.text_to_mongo._client")
async def test_text_to_mongo_pipeline_is_executable(mock_openai_client):
    """Verifica que el pipeline retornado en la respuesta es el sanitizado."""
    pipeline_stages = [
        {"$match": {"status": "in_progress"}},
        {"$limit": 50},
    ]
    llm_response = json.dumps(
        {
            "collection": "process_instances",
            "pipeline": pipeline_stages,
        }
    )
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=make_mock_openai_response(llm_response)
    )
    mock_data = [{"_id": "abc", "status": "in_progress"} for _ in range(5)]
    mcp_client = make_mcp_client(mock_data)

    from app.services.reports import text_to_mongo

    result = await text_to_mongo.generate_and_execute(
        ReportRequest(text="trámites en progreso"), mcp_client
    )

    assert result.pipeline == pipeline_stages
    mcp_client.execute_mongo_query.assert_called_once_with(pipeline_stages)
