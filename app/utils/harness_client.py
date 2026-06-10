from app.config import settings


class HarnessClient:
    """
    Cliente de Feature Flags de Harness.
    En producción se integraría con el SDK real de Harness.
    En desarrollo/test, lee de variables de entorno o retorna True por defecto.
    """

    _ENABLED_FLAGS: set[str] = {
        "ff_ai_voice_form_fill",
        "ff_ai_auto_policy_assignment",
        "ff_ai_voice_diagram_builder",
        "ff_ai_natural_language_reports",
        "ff_ml_predictive_engine",
    }

    def is_enabled(self, flag_id: str) -> bool:
        """
        Verifica si un feature flag está habilitado.
        En entorno de desarrollo, todos los flags están habilitados por defecto.
        En producción, consultar el SDK de Harness.
        """
        if settings.ENVIRONMENT == "development":
            return True
        return flag_id in self._ENABLED_FLAGS
