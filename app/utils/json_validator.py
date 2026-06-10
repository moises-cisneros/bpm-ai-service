import re
from typing import TypeVar, Type

from pydantic import BaseModel, ValidationError


T = TypeVar("T", bound=BaseModel)


class LLMOutputValidationError(Exception):
    """Se lanza cuando el output del LLM no puede ser parseado al schema Pydantic esperado."""

    pass


def validate_llm_output(raw: str, expected_schema: Type[T]) -> T:
    """
    Intenta parsear el output crudo del LLM al schema Pydantic esperado.
    Realiza hasta 2 intentos:
      1. Parseo directo del JSON puro.
      2. Extracción de bloque JSON del texto con regex.
    Lanza LLMOutputValidationError si ambos intentos fallan.
    """
    # Intento 1: JSON puro
    try:
        return expected_schema.model_validate_json(raw)
    except (ValidationError, ValueError):
        pass

    # Intento 2: Extraer JSON del bloque de texto (puede venir con markdown o texto extra)
    # Buscar primero bloque ```json ... ```
    code_block_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if code_block_match:
        try:
            return expected_schema.model_validate_json(code_block_match.group(1))
        except (ValidationError, ValueError):
            pass

    # Buscar objeto JSON directamente en el texto
    json_match = re.search(r"\{.*\}", raw, re.DOTALL)
    if json_match:
        try:
            return expected_schema.model_validate_json(json_match.group())
        except (ValidationError, ValueError):
            pass

    raise LLMOutputValidationError(
        f"El output del LLM no coincide con el schema esperado '{expected_schema.__name__}'. "
        f"Fragmento recibido: {raw[:300]}"
    )
