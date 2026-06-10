# changelog.md — bpm-ai-service

**Repositorio:** `bpm-ai-service`

---

## [2.1.0] — Junio 2026 — Implementación completa de pipelines IA

### Agregado

#### Épica 5 — Form Fill por Voz (AI-06 a AI-12)

- `app/services/stt/whisper_service.py`: `transcribe(audio_base64)` → `(str, int)`, con `language="es"`.
- `app/utils/audio_utils.py`: conversión base64↔bytes, filtro de silencio WAV (RMS dB), validación de tamaño para Whisper.
- `app/services/form_fill/field_extractor.py`: `extract_fields(transcription, form_schema)` — LLM con schema JSON del formulario → `list[ExtractedField]`.
- `app/services/form_fill/form_fill_service.py`: orquestador STT + extracción de campos.
- `app/routers/voice.py`: `POST /api/ai/voice/transcribe` y `POST /api/ai/voice/form-fill` con feature flag y manejo de errores.
- `app/prompts/form_fill_prompt.md`: prompt v1.2 con schema JSON, few-shot y restricción de formato estricto.
- `app/utils/json_validator.py`: `validate_llm_output()` con 2 reintentos (JSON puro → extracción regex de bloque JSON).
- `tests/test_form_fill.py`: 10 casos de prueba (happy path, output malformado, campos parciales, audio ruidoso, texto extra del LLM, formulario vacío, tipos bool/number, audio muy grande, campo SELECT aproximado, privacidad de transcripción).

#### Épica 6 — Clasificación de Política (AI-13 a AI-18)

- `app/services/mcp_client/backend_mcp_client.py`: cliente HTTP async con `httpx.AsyncClient`; métodos `get_policies_catalog`, `execute_mongo_query`, `apply_diagram_operation`, `get_form_schema`.
- `app/services/policy/policy_classifier.py`: `classify(request, mcp_client)` — obtiene catálogo del backend, llama LLM, aplica threshold de confianza (< 0.8 → `requires_human_approval`).
- `app/routers/policy_classifier.py`: `POST /api/ai/classify-policy` con feature flag.
- `app/prompts/policy_classifier_prompt.md`: prompt con catálogo dinámico, tabla de rangos de confianza y restricciones de seguridad.
- `tests/test_policy_classifier.py`: 6 casos de prueba (alta confianza, requires_human_approval, confianza muy baja, output malformado, desde audio, boundary exacto 0.8).

#### Épica 7 — Reportes Text-to-Mongo (AI-19 a AI-24)

- `app/services/reports/query_sanitizer.py`: `sanitize_pipeline()` con lista blanca de stages permitidos y lista negra de stages prohibidos; valida estructura del stage.
- `app/services/reports/text_to_mongo.py`: `generate_and_execute(request, mcp_client)` — LLM genera pipeline, sanitizador lo valida, BackendMcpClient lo ejecuta.
- `app/routers/reports.py`: `POST /api/ai/reports/generate` con feature flag.
- `app/prompts/text_to_mongo_prompt.md`: prompt con schema completo de colecciones `process_instances`, `policies`, `users` y restricciones de solo lectura.
- `tests/test_text_to_mongo.py`: 7 casos de prueba (happy path, bloqueo de $merge, resultado vacío, output malformado, verificación de pipeline ejecutable, todos los stages permitidos, stages prohibidos).

#### Épica 1 — Diseño de Diagrama por Voz (AI-01 a AI-05)

- `app/services/diagram/diagram_intent_service.py`: `execute_command(request, mcp_client)` — LLM interpreta comando → lista de operaciones → BackendMcpClient aplica operaciones.
- `app/routers/diagram.py`: `POST /api/ai/diagram/execute-command` con feature flag.
- `app/prompts/diagram_intent_prompt.md`: prompt con tabla de operaciones disponibles, tipos de nodo y ejemplos few-shot.
- `app/models/diagram_models.py`: `DiagramCommandRequest`, `DiagramOperation` (Literal de ops), `DiagramCommandResponse`.

#### Servidor MCP (AI-25 a AI-29)

- `app/routers/mcp_server.py`: `GET /mcp/tools` (listado con input_schema), `POST /mcp/tools/transcribe_audio`, `POST /mcp/tools/fill_form_from_audio`, `POST /mcp/tools/classify_policy`, `POST /mcp/tools/generate_mongo_query` (sin ejecutar).

#### Épica 8 — Motor Predictivo ML (AI-30 a AI-33)

- `app/services/ml_engine/delay_risk_model.py`: Modelo Scikit-Learn (simulado) para Predicción de Riesgo de Demora.
- `app/services/ml_engine/priority_scorer.py`: Modelo Scikit-Learn (simulado) para Recomendaciones de Prioridad basado en SLA y características del cliente/trámite.
- `app/services/ml_engine/anomaly_detector.py`: Modelo TensorFlow (RNN/LSTM simulado) para Detección de Anomalías en el grafo de ejecución.
- `app/models/ml_models.py`: Modelos Pydantic v2 `RiskLevel`, `DelayRiskPrediction`, `PriorityScorePrediction`, `AnomalyPrediction`, `MLPredictionResponse`, `MLPredictionRequest`.
- `app/routers/ml_predictions.py`: Endpoints `/api/ai/ml/predict-risk`, `/api/ai/ml/priority-score`, `/api/ai/ml/detect-anomaly` con guardado asíncrono en MongoDB vía BackgroundTasks y BackendMcpClient.
- `tests/test_ml_engine.py`: Pruebas automatizadas para los tres endpoints predictivos.


#### Infraestructura transversal

- `app/config.py`: Settings con pydantic-settings.
- `app/utils/harness_client.py`: Feature flag client (todos habilitados en desarrollo).
- `app/utils/prompt_loader.py`: `load_prompt()` + `load_prompt_cached()` con LRU cache.
- `app/main.py`: Entry point FastAPI con todos los routers registrados y `/api/ai/health`.
- `requirements.txt`, `pytest.ini`.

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
