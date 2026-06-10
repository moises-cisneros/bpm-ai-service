from pathlib import Path
from functools import lru_cache


PROMPTS_DIR = Path(__file__).parent.parent / "prompts"


def load_prompt(prompt_name: str) -> str:
    """Carga un prompt desde el directorio app/prompts/."""
    prompt_path = PROMPTS_DIR / prompt_name
    if not prompt_path.exists():
        raise FileNotFoundError(f"Prompt no encontrado: {prompt_path}")
    return prompt_path.read_text(encoding="utf-8")


@lru_cache(maxsize=16)
def load_prompt_cached(prompt_name: str) -> str:
    """
    Versión con caché LRU del loader de prompts.
    Nota: el caché no se invalida automáticamente si el archivo cambia en disco.
    Para forzar recarga, reiniciar el proceso o limpiar el caché con load_prompt_cached.cache_clear().
    """
    return load_prompt(prompt_name)
