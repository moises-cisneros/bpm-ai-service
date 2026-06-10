import json

from openai import AsyncOpenAI
from pydantic import BaseModel

from app.config import settings
from app.models.voice_models import FormField, ExtractedField
from app.utils.json_validator import validate_llm_output
from app.utils.prompt_loader import load_prompt_cached


_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)


class _FieldExtractionResult(BaseModel):
    fields: list[ExtractedField]


def _form_schema_to_json(form_schema: list[FormField]) -> str:
    return json.dumps(
        [field.model_dump() for field in form_schema],
        ensure_ascii=False,
        indent=2,
    )


async def extract_fields(
    transcription: str,
    form_schema: list[FormField],
) -> list[ExtractedField]:
    """
    Usa el LLM para extraer los valores de cada campo del formulario
    a partir de la transcripción de audio.
    """
    prompt_template = load_prompt_cached("form_fill_prompt.md")
    prompt = prompt_template.replace("{schema}", _form_schema_to_json(form_schema))

    response = await _client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": transcription},
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
    )

    raw_json = response.choices[0].message.content
    result = validate_llm_output(raw_json, _FieldExtractionResult)
    return result.fields
