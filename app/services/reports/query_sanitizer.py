ALLOWED_STAGES: frozenset[str] = frozenset(
    {
        "$match",
        "$group",
        "$sort",
        "$project",
        "$lookup",
        "$unwind",
        "$limit",
        "$skip",
        "$count",
        "$addFields",
    }
)

FORBIDDEN_STAGES: frozenset[str] = frozenset(
    {
        "$merge",
        "$out",
        "$set",
        "$unset",
        "$replaceRoot",
        "$replaceWith",
        "$indexStats",
        "$planCacheStats",
        "$currentOp",
        "$listLocalSessions",
        "$listSessions",
    }
)


class QuerySanitizationError(Exception):
    """Se lanza cuando el pipeline generado por el LLM contiene operaciones no permitidas."""

    pass


def sanitize_pipeline(pipeline: list[dict]) -> list[dict]:
    """
    Valida que todos los stages del pipeline sean de la lista blanca de operaciones
    de solo lectura permitidas.

    Raises:
        QuerySanitizationError: si el pipeline contiene un stage prohibido o desconocido.
    """
    if not isinstance(pipeline, list):
        raise QuerySanitizationError("El pipeline debe ser una lista de stages.")

    for i, stage in enumerate(pipeline):
        if not isinstance(stage, dict) or len(stage) != 1:
            raise QuerySanitizationError(
                f"Stage #{i} tiene formato inválido: cada stage debe ser un dict con exactamente una clave."
            )

        stage_name = next(iter(stage.keys()))

        if stage_name in FORBIDDEN_STAGES:
            raise QuerySanitizationError(
                f"Stage prohibido en posición #{i}: '{stage_name}'. "
                f"Solo se permiten operaciones de lectura."
            )

        if stage_name not in ALLOWED_STAGES:
            raise QuerySanitizationError(
                f"Stage desconocido en posición #{i}: '{stage_name}'. "
                f"Stages permitidos: {sorted(ALLOWED_STAGES)}"
            )

    return pipeline
