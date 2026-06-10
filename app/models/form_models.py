# Re-exporta los modelos de Form Fill desde voice_models.
# Los modelos FormFillRequest y FormFillResponse viven en voice_models.py
# porque comparten FormField y ExtractedField con el pipeline STT.
# Este módulo los re-exporta para que la arquitectura los pueda importar
# desde app.models.form_models si se prefiere esa ruta.

from app.models.voice_models import (  # noqa: F401
    FormField,
    FormFillRequest,
    FormFillResponse,
    ExtractedField,
)
