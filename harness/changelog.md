# changelog.md — bpm-ai-service

**Repositorio:** `bpm-ai-service`

---

## [2.0.0] — Junio 2026 — Ciclo 2

### Agregado

- Pipeline STT (Speech-to-Text) con OpenAI Whisper: endpoint `/api/ai/voice/transcribe`.
- Pipeline Form Fill: endpoint `/api/ai/voice/form-fill` (STT + LLM extracción de campos).
- Pipeline Policy Classifier: endpoint `/api/ai/classify-policy` con threshold de confianza (0.8 aprobación humana, 0.5 solicitar más info).
- Pipeline Text-to-Mongo: endpoint `/api/ai/reports/generate` con QuerySanitizer de solo lectura.
- Pipeline Diagram Intent Builder: endpoint `/api/ai/diagram/execute-command`.
- Servidor MCP: `/mcp/tools/*` con 4 herramientas (transcribe_audio, fill_form_from_audio, classify_policy, generate_mongo_query).
- BackendMcpClient: cliente HTTP async para consumir MCPs del bpm-backend.
- Sistema de prompts como archivos Markdown versionados en `app/prompts/`.
- Validación obligatoria de output LLM con `validate_llm_output()` y Pydantic v2.
- QuerySanitizer: lista blanca de MongoDB stages permitidos.
- Integración con Feature Flags de Harness.

---

## [1.0.0] — Ciclo 1 (Primer Parcial)

### Agregado

- Estructura base de FastAPI con configuración pydantic-settings.
- Prototipo de transcripción de audio (experimental).
