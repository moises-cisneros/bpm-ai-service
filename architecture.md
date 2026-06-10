# architecture.md — bpm-ai-service (Python / FastAPI)

**Proyecto:** FlowGov — Motor de Políticas de Negocio con IA  
**Repositorio:** `bpm-ai-service`  
**Stack:** Python 3.11 · FastAPI · LangChain · OpenAI/Whisper · spaCy · TensorFlow · Scikit-Learn · Pydantic v2  
**Versión:** 2.0 (Ciclo 1 + Ciclo 2)

---

## 1. Responsabilidades del Repositorio

Este repositorio es el **orquestador de IA y Motor Predictivo del sistema FlowGov**. Centraliza todos los pipelines de inteligencia artificial (NLP/LLM) y los modelos de Deep Learning (TensorFlow/Scikit-Learn), integrándose con el backend mediante MCP Tools HTTP y consultas asíncronas a MongoDB.

| Responsabilidad | Descripción |
|---|---|
| **STT (Speech-to-Text)** | Transcripción de audio a texto usando OpenAI Whisper |
| **Diseño Asistido por Voz** | Edición de diagramas de actividades mediante voz y texto con IA (Exclusivo Administrador) |
| **Form Fill NLP** | Llenado automático de formularios desde transcripción |
| **Asignación Predictiva Automática** | Clasificación automática de política de negocio desde descripción de cliente e inicio automático |
| **Text-to-Mongo** | Traducción de lenguaje natural a MongoDB Aggregation Pipeline |
| **Motor Predictivo (TensorFlow)** | Análisis asíncrono de `process_instances` para generar métricas de riesgo, prioridad y anomalías |
| **Servidor MCP** | Expone herramientas IA consumibles por agentes externos vía MCP over HTTP |

---

## 2. Estructura de Directorios

```
bpm-ai-service/
├── app/
│   ├── main.py                          # Entry point FastAPI
│   ├── config.py                        # Settings (pydantic-settings)
│   │
│   ├── routers/
│   │   ├── diagram.py                   # /api/ai/diagram/* — Diseño Asistido por Voz
│   │   ├── voice.py                     # /api/ai/voice/* — STT + Form Fill
│   │   ├── policy_classifier.py         # /api/ai/classify-policy — Auto-asignación
│   │   ├── reports.py                   # /api/ai/reports/* — Text-to-Mongo
│   │   ├── ml_predictions.py            # /api/ai/ml/* — Endpoints para inferencia de TF
│   │   └── mcp_server.py                # /mcp/tools/* — Servidor MCP público IA
│   │
│   ├── services/
│   │   ├── diagram/
│   │   │   └── diagram_intent_service.py    # LLM → mapeo de comando a operación de diagrama
│   │   ├── stt/
│   │   │   └── whisper_service.py       # Transcripción audio → texto (Whisper)
│   │   ├── form_fill/
│   │   │   ├── form_fill_service.py     # Orquestador del pipeline form fill
│   │   │   └── field_extractor.py       # LLM → extracción de entidades por campo
│   │   ├── policy/
│   │   │   └── policy_classifier.py     # LLM → clasificación de política
│   │   ├── reports/
│   │   │   ├── text_to_mongo.py         # LLM → MongoDB aggregation pipeline
│   │   │   └── query_sanitizer.py       # Validar que pipeline es solo lectura
│   │   ├── ml_engine/                   # Flujo TensorFlow / Scikit-Learn
│   │   │   ├── delay_risk_model.py      # Modelo: Predicción de Riesgo de Demora
│   │   │   ├── priority_scorer.py       # Modelo: Recomendaciones de Prioridad
│   │   │   └── anomaly_detector.py      # Modelo: Detección de Anomalías (Secuencias)
│   │   └── mcp_client/
│   │       └── backend_mcp_client.py    # Cliente HTTP para consumir MCPs del backend
│   │
│   ├── models/
│   │   ├── diagram_models.py            # DiagramCommand, DiagramOperation
│   │   ├── voice_models.py              # Pydantic models: VoiceRequest, TranscriptionResult
│   │   ├── form_models.py               # FormFillRequest, FormFillResponse
│   │   ├── policy_models.py             # PolicyClassificationRequest/Response
│   │   ├── report_models.py             # ReportRequest, MongoQueryResult
│   │   └── ml_models.py                 # Tipos de predicciones (RiskLevel, PriorityScore)
│   │
│   ├── prompts/
│   │   ├── diagram_intent_prompt.md     # System prompt para operaciones de diagrama
│   │   ├── form_fill_prompt.md          # System prompt para extracción de campos
│   │   ├── policy_classifier_prompt.md  # System prompt para clasificación de política
│   │   └── text_to_mongo_prompt.md      # System prompt para generación de queries
│   │
│   └── utils/
│       ├── audio_utils.py               # Conversión de formatos de audio
│       ├── json_validator.py            # Validación de JSON output de LLM
│       └── harness_client.py            # Feature Flag evaluation
│
├── tests/
│   ├── test_stt.py
│   ├── test_form_fill.py
│   ├── test_text_to_mongo.py
│   ├── test_policy_classifier.py
│   └── test_ml_engine.py
│
├── requirements.txt
├── Dockerfile
└── .env.example
```

---

## 3. Arquitectura de Pipelines de IA y ML

### 3.1 Motor Predictivo (TensorFlow / Scikit-Learn)

El servicio actúa como un consumidor asíncrono que evalúa el histórico de `process_instances` en MongoDB.
Extrae únicamente 3 métricas exclusivas para la gestión del Administrador:

1. **Predicción de Riesgo de Demora:** Utiliza Scikit-Learn (Regresión / Survival Analysis) basado en los tiempos muertos de las `process_instances` pasadas. Arroja un `RISK_LEVEL` (BAJO, MEDIO, ALTO) por trámite activo.
2. **Recomendaciones de Prioridad:** Scoring predictivo basado en características del trámite y cliente. Útil para reordenar las colas de trabajo (Exclusivo Administrador).
3. **Detección de Anomalías:** Red Neuronal Recurrente (RNN/LSTM) en TensorFlow que evalúa el grafo de la política versus los `task_records` reales. Dispara alertas de anomalía si detecta saltos o desviaciones irregulares en la secuencia de ejecución.

Los resultados de esta predicción se inyectan en MongoDB, en la colección `ml_predictions` como una Caché de Predicciones, utilizando el *Extended Reference Pattern* para evitar reprocesamientos concurrentes cada vez que el Administrador carga el Dashboard.

### 3.2 Pipeline: Asignación Predictiva Automática (Ciclo 2)

```
App Móvil (Cliente)
    │
    │  POST /api/ai/classify-policy
    │  { audio_base64 }
    ▼
[WhisperService]
    │  transcribe → "Quiero instalar un medidor nuevo en mi domicilio"
    ▼
[BackendMcpClient.get_policies_catalog()]
    │  Obtiene catálogo configurable
    ▼
[PolicyClassifierService]
    │  LLM call → Mapea intención a PolicyId
    ▼
[BackendMcpClient]
    │  Inicia automáticamente la instancia en bpm-backend.
    ▼
Response: PolicyClassificationResponse (PolicyId, processId)
```

### 3.3 Pipeline: Text-to-Mongo

```
Administrador
    │
    │  POST /api/ai/reports/generate
    │  { text: "Trámites del Dep. Técnico entre 1 y 31 de mayo" }
    ▼
[TextToMongoService]
    │  System Prompt: "Genera un MongoDB Aggregation Pipeline para esta consulta. Solo LECTURA."
    │  LLM call → { pipeline: [{ $match: {...} }, { $group: {...} }] }
    ▼
[QuerySanitizer]
    │  Verifica que el pipeline no contenga $merge, $out, $set en nivel raíz
    ▼
[BackendMcpClient.execute_mongo_query(pipeline)]
    │  Envía pipeline al backend para ejecución segura
    ▼
Response: { data: [...], columns: [...], rowCount: N }
```

### 3.4 Pipeline: Diseño Asistido por Voz (Edición de Diagramas)

```
Administrador (Angular Web)
    │
    │  POST /api/ai/diagram/execute-command
    │  { text: "Añade un nodo Validar Documento conectado desde Inicio" }
    ▼
[DiagramIntentService]
    │  System Prompt: "Mapea esto a operaciones del diagrama: add_node, connect_nodes..."
    │  LLM call → [ { "type": "add_node", "label": "Validar Documento" }, { "type": "connect_nodes", "from": "Inicio", "to": "Validar Documento" } ]
    ▼
[BackendMcpClient.apply_diagram_operation(operations)]
    │  Persiste y actualiza la política en MongoDB vía backend
    ▼
Response: { success: true, updatedPolicy: {...} }
```

---

## 4. Endpoints FastAPI

### Base URL: `/api/ai`

| Method | Path | Descripción | Feature Flag |
|---|---|---|---|
| `POST` | `/diagram/execute-command` | Comando NLP a operación de diagrama | `ff_ai_voice_diagram_builder` |
| `POST` | `/voice/transcribe` | Transcribir audio a texto (Whisper) | `ff_ai_voice_form_fill` |
| `POST` | `/voice/form-fill` | Transcribir + extraer campos de formulario | `ff_ai_voice_form_fill` |
| `POST` | `/classify-policy` | Asignación predictiva e inicio | `ff_ai_auto_policy_assignment` |
| `POST` | `/reports/generate` | Generar query MongoDB desde NLP (Solo Admin) | `ff_ai_natural_language_reports` |
| `POST` | `/ml/predict-risk` | Inferencia TensorFlow (Riesgo Demora) | `ff_ml_predictive_engine` |
| `POST` | `/ml/detect-anomaly` | Inferencia TensorFlow (Anomalías de secuencia) | `ff_ml_predictive_engine` |
| `POST` | `/ml/priority-score` | Inferencia ML (Recomendación Prioridad) | `ff_ml_predictive_engine` |
| `GET` | `/health` | Health check del servicio | — |

---

## 5. Integración con MCPs del Backend

`bpm-ai-service` actúa como **consumidor** de los MCPs expuestos por `bpm-backend`.

```python
# backend_mcp_client.py
class BackendMcpClient:
    BASE_URL = settings.BACKEND_MCP_BASE_URL  # http://bpm-backend:8080/api/mcp/tools
    API_KEY = settings.MCP_INTERNAL_API_KEY
    
    async def get_policies_catalog(self, page: int = 0, size: int = 50) -> list[PolicySummary]:
        return await self._call("get_policies_catalog", {"page": page, "size": size})
    
    async def execute_mongo_query(self, pipeline: list[dict]) -> list[dict]:
        return await self._call("execute_mongo_query", {"pipeline": pipeline})
    
    async def get_form_schema(self, policy_id: str, node_id: str) -> list[FormField]:
        return await self._call("get_form_schema", {"policyId": policy_id, "nodeId": node_id})
    
    async def _call(self, tool_name: str, params: dict) -> Any:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.BASE_URL}/{tool_name}",
                json=params,
                headers={"X-MCP-Api-Key": self.API_KEY},
                timeout=30.0
            )
            response.raise_for_status()
            return response.json()
```

---

## 6. Gestión de Prompts

Los prompts del sistema son archivos Markdown versionados en `app/prompts/`. Esto permite iterar y hacer A/B testing fácilmente.

---

## 7. Variables de Entorno

```env
# .env.example
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o
WHISPER_MODEL=whisper-1

BACKEND_MCP_BASE_URL=http://bpm-backend:8080/api/mcp/tools
MCP_INTERNAL_API_KEY=internal-secret-key

HARNESS_SDK_KEY=...

LOG_LEVEL=INFO
ENVIRONMENT=development
```

---

## 8. Estrategia de Validación de Output LLM

Todo output de LLM pasa por validación de Pydantic antes de ser retornado.

---

## 9. Feature Flags (Harness)

| Flag ID | Pipeline Afectado |
|---|---|
| `ff_ai_voice_diagram_builder` | `/diagram/execute-command` — Diseño asistido por voz/texto |
| `ff_ai_voice_form_fill` | `/voice/form-fill` — STT + Form Fill |
| `ff_ai_auto_policy_assignment` | `/classify-policy` — Asignación automática cliente |
| `ff_ai_natural_language_reports` | `/reports/generate` — Restringido al Admin |
| `ff_ml_predictive_engine` | Motor TensorFlow (Risk, Priority, Anomaly) |
