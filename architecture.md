# architecture.md — bpm-ai-service (Python / FastAPI)

**Proyecto:** FlowGov — Motor de Políticas de Negocio con IA  
**Repositorio:** `bpm-ai-service`  
**Stack:** Python 3.11 · FastAPI · LangChain · OpenAI/Whisper · spaCy · TensorFlow · Pydantic v2  
**Versión:** 2.0 (Ciclo 1 + Ciclo 2)

---

## 1. Responsabilidades del Repositorio

Este repositorio es el **orquestador de IA del sistema FlowGov**. Centraliza todos los pipelines de inteligencia artificial e integra con el backend mediante MCP Tools HTTP.

| Responsabilidad | Descripción |
|---|---|
| **STT (Speech-to-Text)** | Transcripción de audio a texto usando OpenAI Whisper |
| **Form Fill NLP** | Llenado automático de formularios desde transcripción (CU-13) |
| **Policy Classifier** | Clasificación automática de política de negocio desde descripción de cliente (CU-14) |
| **Text-to-Mongo** | Traducción de lenguaje natural a MongoDB Aggregation Pipeline (CU-15) |
| **Diagram AI Builder** | Interpretación de comandos para operaciones sobre diagramas GoJS (CU-03) |
| **Analytics & Predictions** | Integración con ml-service TensorFlow para predicciones (CU-17) |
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
│   │   ├── voice.py                     # /api/ai/voice/* — STT + Form Fill
│   │   ├── diagram.py                   # /api/ai/diagram/* — Diagram Builder IA
│   │   ├── policy_classifier.py         # /api/ai/classify-policy — Auto-asignación
│   │   ├── reports.py                   # /api/ai/reports/* — Text-to-Mongo
│   │   └── mcp_server.py                # /mcp/tools/* — Servidor MCP público IA
│   │
│   ├── services/
│   │   ├── stt/
│   │   │   └── whisper_service.py       # Transcripción audio → texto (Whisper)
│   │   ├── form_fill/
│   │   │   ├── form_fill_service.py     # Orquestador del pipeline form fill
│   │   │   └── field_extractor.py       # LLM → extracción de entidades por campo
│   │   ├── diagram/
│   │   │   └── diagram_intent_service.py # LLM → operaciones de diagrama
│   │   ├── policy/
│   │   │   └── policy_classifier.py     # LLM → clasificación de política
│   │   ├── reports/
│   │   │   ├── text_to_mongo.py         # LLM → MongoDB aggregation pipeline
│   │   │   └── query_sanitizer.py       # Validar que pipeline es solo lectura
│   │   └── mcp_client/
│   │       └── backend_mcp_client.py    # Cliente HTTP para consumir MCPs del backend
│   │
│   ├── models/
│   │   ├── voice_models.py              # Pydantic models: VoiceRequest, TranscriptionResult
│   │   ├── form_models.py               # FormFillRequest, FormFillResponse
│   │   ├── diagram_models.py            # DiagramCommand, DiagramOperation
│   │   ├── policy_models.py             # PolicyClassificationRequest/Response
│   │   └── report_models.py             # ReportRequest, MongoQueryResult
│   │
│   ├── prompts/
│   │   ├── form_fill_prompt.md          # System prompt para extracción de campos
│   │   ├── diagram_intent_prompt.md     # System prompt para operaciones de diagrama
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
│   └── test_policy_classifier.py
│
├── requirements.txt
├── Dockerfile
└── .env.example
```

---

## 3. Arquitectura de Pipelines de IA

### 3.1 Pipeline: Form Fill por Voz (Feature 5.1)

```
Cliente/Funcionario
    │
    │  POST /api/ai/voice/form-fill
    │  { audio_base64, form_schema: [FormField] }
    ▼
[WhisperService]
    │  transcribe(audio) → "Fui el lunes, encontré fuga de gas, el medidor marcaba 340"
    ▼
[FieldExtractorService]
    │  System Prompt: "Dado el schema del formulario {fields}, extrae el valor de cada campo..."
    │  LLM call → JSON estructurado: { fecha_visita: "lunes", descripcion: "fuga de gas", lectura: 340 }
    ▼
Response: FormFillResponse
    { fields: [{ fieldId, label, extractedValue, confidence }], rawTranscription }
```

### 3.2 Pipeline: Clasificación Automática de Política (Feature 6.1)

```
App Móvil (Cliente)
    │
    │  POST /api/ai/classify-policy
    │  { audio_base64 | text }
    ▼
[WhisperService] (si audio)
    │  transcribe → "Quiero instalar un medidor nuevo en mi domicilio"
    ▼
[BackendMcpClient.get_policies_catalog()]
    │  Obtiene lista de políticas publicadas: [{ id, name, description }]
    ▼
[PolicyClassifierService]
    │  System Prompt: "Dada esta lista de políticas y esta descripción del cliente,
    │   determina cuál política corresponde. Responde con { policyId, confidence, reasoning }"
    │  LLM call → { policyId: "abc123", confidence: 0.93, reasoning: "..." }
    ▼
Response: PolicyClassificationResponse
    { policyId, policyName, confidence, requiresHumanApproval: confidence < 0.8 }
```

### 3.3 Pipeline: Text-to-Mongo (Feature 7.1)

```
Administrador
    │
    │  POST /api/ai/reports/generate
    │  { text: "Trámites del Dep. Técnico entre 1 y 31 de mayo" }
    ▼
[TextToMongoService]
    │  System Prompt: "Genera un MongoDB Aggregation Pipeline para esta consulta.
    │   Solo operaciones de LECTURA. Colecciones disponibles: process_instances, policies, users..."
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

### 3.4 Pipeline: Diagram Intent Builder (Feature 1.3)

```
Administrador (Angular)
    │
    │  POST /api/ai/diagram/execute-command
    │  { policyId, command: "Crea actividad Revisión Legal en Jurídico, conectar desde Validación Técnica" }
    ▼
[DiagramIntentService]
    │  System Prompt: "Convierte este comando en una lista de operaciones del diagrama.
    │   Operaciones disponibles: add_node, connect_nodes, set_condition, assign_department, move_node"
    │  LLM call → { operations: [
    │      { op: "add_node", label: "Revisión Legal", department: "Jurídico", type: "ACTION" },
    │      { op: "connect_nodes", from: "Validación Técnica", to: "Revisión Legal", condition: null }
    │  ]}
    ▼
[BackendMcpClient.apply_diagram_operation(policyId, operations)]
    │  Envia operaciones al backend para persistencia y broadcast WS
    ▼
Response: { success: true, appliedOperations: [...], updatedNodeIds: [...] }
```

---

## 4. Endpoints FastAPI

### Base URL: `/api/ai`

| Method | Path | Descripción | Feature Flag |
|---|---|---|---|
| `POST` | `/voice/transcribe` | Transcribir audio a texto (Whisper) | `ff_ai_voice_form_fill` |
| `POST` | `/voice/form-fill` | Transcribir + extraer campos de formulario | `ff_ai_voice_form_fill` |
| `POST` | `/classify-policy` | Clasificar política desde descripción de voz/texto | `ff_ai_auto_policy_assignment` |
| `POST` | `/diagram/execute-command` | Interpretar y ejecutar comando de diagrama | `ff_ai_voice_diagram_builder` |
| `POST` | `/reports/generate` | Generar query MongoDB desde lenguaje natural | `ff_ai_natural_language_reports` |
| `GET` | `/health` | Health check del servicio | — |

### Servidor MCP: `/mcp/tools`

| Method | Path | Tool | Descripción |
|---|---|---|---|
| `GET` | `/mcp/tools` | — | Listado de tools disponibles |
| `POST` | `/mcp/tools/transcribe_audio` | `transcribe_audio` | Tool MCP: STT |
| `POST` | `/mcp/tools/fill_form_from_audio` | `fill_form_from_audio` | Tool MCP: Form Fill |
| `POST` | `/mcp/tools/classify_policy` | `classify_policy` | Tool MCP: Policy Classifier |
| `POST` | `/mcp/tools/generate_mongo_query` | `generate_mongo_query` | Tool MCP: Text-to-Mongo |

---

## 5. Integración con MCPs del Backend

`bpm-ai-service` actúa como **consumidor** de los MCPs expuestos por `bpm-backend`. El cliente está implementado en `backend_mcp_client.py`.

```python
# backend_mcp_client.py
class BackendMcpClient:
    BASE_URL = settings.BACKEND_MCP_BASE_URL  # http://bpm-backend:8080/api/mcp/tools
    API_KEY = settings.MCP_INTERNAL_API_KEY
    
    async def get_policies_catalog(self, page: int = 0, size: int = 50) -> list[PolicySummary]:
        return await self._call("get_policies_catalog", {"page": page, "size": size})
    
    async def execute_mongo_query(self, pipeline: list[dict]) -> list[dict]:
        return await self._call("execute_mongo_query", {"pipeline": pipeline})
    
    async def apply_diagram_operation(self, policy_id: str, operation: dict) -> dict:
        return await self._call("apply_diagram_operation", {"policyId": policy_id, "operation": operation})
    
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

Los prompts del sistema son archivos Markdown versionados en `app/prompts/`. Esto permite:

- Iterar y mejorar prompts sin cambiar código.
- Hacer A/B testing de diferentes versiones del prompt.
- Auditar el historial de cambios de prompts con git.

### Estructura de cada prompt

```markdown
# [Nombre del Prompt]
## Role
Eres un experto en...

## Context
Información del dominio disponible:
{context_placeholder}

## Task
Tu tarea es...

## Output Format
Responde ÚNICAMENTE con JSON válido con este schema:
{schema}

## Constraints
- ...
```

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

Todo output de LLM pasa por validación antes de ser retornado al cliente:

```python
# json_validator.py
def validate_llm_output(raw: str, expected_schema: type[BaseModel]) -> BaseModel:
    try:
        # Intento 1: el LLM respondió JSON puro
        return expected_schema.model_validate_json(raw)
    except ValidationError:
        # Intento 2: extraer JSON del bloque de texto
        json_match = re.search(r'\{.*\}', raw, re.DOTALL)
        if json_match:
            return expected_schema.model_validate_json(json_match.group())
        # Fallo total: retornar error estructurado
        raise LLMOutputValidationError(f"LLM output did not match expected schema: {raw[:200]}")
```

---

## 9. Feature Flags (Harness)

| Flag ID | Pipeline Afectado |
|---|---|
| `ff_ai_voice_form_fill` | `/voice/form-fill` — STT + Form Fill |
| `ff_ai_auto_policy_assignment` | `/classify-policy` |
| `ff_ai_voice_diagram_builder` | `/diagram/execute-command` |
| `ff_ai_natural_language_reports` | `/reports/generate` |
| `ff_ml_predictive_engine` | Integración con ml-service TensorFlow |
