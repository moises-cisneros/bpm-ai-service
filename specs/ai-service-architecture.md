# ARCHITECTURE.md — Microservicio IA (ai-service)

Fuente de verdad del microservicio Python. Este servicio **nunca es llamado directamente por el frontend**. Solo acepta peticiones de la red interna provenientes de `flow-backend`. Ver el flujo completo en la sección §1.

---

## 1. Posición en el Sistema y Flujo de Seguridad

```
[Angular Frontend]
    │  JWT en Authorization header
    ▼
[Spring Boot — flow-backend]          ← Valida JWT con Spring Security
    │  Verifica rol ADMINISTRADOR      ← Verifica que es el hostAdminId de la política
    │  Petición interna sin JWT público
    │  Agrega header: X-Internal-Token (secreto compartido)
    ▼
[FastAPI — ai-service]                ← Solo acepta X-Internal-Token
    │  Llama al LLM via LangChain
    ▼
[LLM Provider — OpenAI / Anthropic]
    │
    ▼
[FastAPI]  →  JSON estructurado (DiagramCommand)
    │
[Spring Boot]  →  Reenvía respuesta al frontend
    │             Opcionalmente la publica vía STOMP
    ▼
[Angular / GoJS]  →  Aplica el comando al diagrama
```

### 1.1 Autenticación Interna (`X-Internal-Token`)

FastAPI no valida JWTs de usuarios. Solo verifica un secreto compartido entre los dos servicios, configurado como variable de entorno en ambos.

```python
# app/core/security.py
from fastapi import Header, HTTPException, status
from app.core.config import settings

async def verify_internal_token(x_internal_token: str = Header(...)):
    if x_internal_token != settings.INTERNAL_SECRET:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
```

Este dependency se inyecta en todos los routers. FastAPI rechaza cualquier petición sin el header correcto antes de ejecutar lógica alguna.

---

## 2. Estructura del Proyecto

```
ai-service/
├── app/
│   ├── main.py                  # FastAPI app, registro de routers
│   ├── core/
│   │   ├── config.py            # Settings con Pydantic BaseSettings (.env)
│   │   ├── security.py          # Dependency verify_internal_token
│   │   └── llm_client.py        # Instancia singleton de LangChain LLM
│   ├── features/
│   │   ├── diagram/
│   │   │   ├── router.py        # POST /diagram/command
│   │   │   ├── service.py       # Lógica LangChain + parsing
│   │   │   └── schemas.py       # Pydantic models (request/response)
│   │   └── ocr/
│   │       ├── router.py        # POST /ocr/extract
│   │       ├── service.py       # Lógica OCR cognitivo
│   │       └── schemas.py
├── specs/
│   └── ARCHITECTURE.md          # Este archivo
├── tests/
├── .env.example
├── Dockerfile
└── requirements.txt
```

---

## 3. Librerías y Justificación

| Librería            | Versión | Uso                                      |
| ------------------- | ------- | ---------------------------------------- |
| `fastapi`           | 0.111+  | Framework HTTP async                     |
| `uvicorn`           | latest  | ASGI server                              |
| `pydantic` v2       | 2.x     | Validación de schemas y settings         |
| `pydantic-settings` | 2.x     | Configuración desde `.env`               |
| `langchain`         | 0.2+    | Orquestación de llamadas al LLM          |
| `langchain-openai`  | latest  | Adapter OpenAI / Azure OpenAI            |
| `pillow`            | latest  | Procesamiento de imágenes para OCR       |
| `pytesseract`       | latest  | OCR local (fallback sin costo)           |
| `httpx`             | latest  | Cliente HTTP async (usado por LangChain) |
| `python-multipart`  | latest  | Upload de archivos en FastAPI            |

---

## 4. Endpoint 1: `POST /diagram/command`

Recibe un prompt de texto del administrador y retorna un `DiagramCommand` estructurado que GoJS en el frontend puede ejecutar directamente. Ver el contrato `DiagramCommand` en `architect-flow/specs/ARCHITECTURE.md §3.3`.

### 4.1 Schemas Pydantic

`DiagramCommandRequest` recibe `available_departments` inyectado por Spring Boot (nunca por el frontend). El LLM usará esta lista para asignar `swimlane_id` verídicos. Ver la inyección en `flow-backend/specs/ARCHITECTURE.md §5.4`.

```python
# app/features/diagram/schemas.py
from pydantic import BaseModel
from enum import Enum
from typing import Literal

class NodeType(str, Enum):
    ACTION = "ACTION"
    DECISION = "DECISION"
    START = "START"
    END = "END"

class DepartmentInfo(BaseModel):
    id: str           # ID del nodo Swimlane en GoJS / MongoDB
    name: str         # Nombre legible del departamento (ej. "Medición")

class AddNodePayload(BaseModel):
    id: str
    label: str
    node_type: NodeType
    swimlane_id: str  # DEBE ser uno de los IDs de available_departments
    position: str     # formato GoJS: "x y"

class AddEdgePayload(BaseModel):
    id: str
    from_node_id: str
    to_node_id: str
    label: str | None = None

class DeleteNodePayload(BaseModel):
    id: str

class DiagramCommand(BaseModel):
    type: Literal["ADD_NODE", "ADD_EDGE", "DELETE_NODE", "MOVE_NODE"]
    payload: AddNodePayload | AddEdgePayload | DeleteNodePayload

class DiagramCommandRequest(BaseModel):
    prompt: str
    policy_id: str
    current_diagram_json: str
    available_departments: list[DepartmentInfo]  # inyectado por Spring Boot, obligatorio

class DiagramCommandResponse(BaseModel):
    commands: list[DiagramCommand]
    explanation: str
```

### 4.2 Servicio con LangChain y Structured Output

`available_departments` se serializa e inserta en el System Prompt. LangChain con `with_structured_output` fuerza al LLM a devolver únicamente `swimlane_id` valores que existen en esa lista.

```python
# app/features/diagram/service.py
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from app.features.diagram.schemas import DiagramCommandResponse, DiagramCommandRequest
from app.core.config import settings

SYSTEM_PROMPT = """
Eres un asistente experto en diseño de flujos de trabajo (BPM).
Recibes el estado actual de un diagrama GoJS en JSON y una instrucción en lenguaje natural.

DEPARTAMENTOS DISPONIBLES EN ESTA POLÍTICA (usa ÚNICAMENTE estos IDs):
{departments_list}

REGLA CRÍTICA: El campo `swimlane_id` de cualquier ADD_NODE DEBE ser uno de los IDs
de la lista anterior. Está terminantemente prohibido inventar o reutilizar IDs que no
estén en esa lista. Si la instrucción no especifica un departamento, infiere el más
adecuado por el contexto del label.

Responde ÚNICAMENTE con el JSON del schema indicado. El campo 'explanation' debe estar
en español y describir brevemente las acciones realizadas.
"""

async def generate_diagram_commands(req: DiagramCommandRequest) -> DiagramCommandResponse:
    # Serializar la lista de departamentos para el prompt
    departments_list = "\n".join(
        f"  - id: \"{d.id}\" | nombre: \"{d.name}\""
        for d in req.available_departments
    )

    llm = ChatOpenAI(
        model=settings.LLM_MODEL,
        temperature=0,
        api_key=settings.OPENAI_API_KEY,
    )
    structured_llm = llm.with_structured_output(DiagramCommandResponse)

    prompt_template = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("human", "Diagrama actual:\n{diagram}\n\nInstrucción:\n{prompt}"),
    ])

    chain = prompt_template | structured_llm
    return await chain.ainvoke({
        "departments_list": departments_list,
        "diagram": req.current_diagram_json,
        "prompt": req.prompt,
    })
```

### 4.3 Router

```python
# app/features/diagram/schemas.py
from pydantic import BaseModel
from enum import Enum
from typing import Literal, Union

class NodeType(str, Enum):
    ACTION = "ACTION"
    DECISION = "DECISION"
    START = "START"
    END = "END"

class AddNodePayload(BaseModel):
    id: str
    label: str
    node_type: NodeType
    swimlane_id: str
    position: str  # formato GoJS: "x y"

class AddEdgePayload(BaseModel):
    id: str
    from_node_id: str
    to_node_id: str
    label: str | None = None

class DeleteNodePayload(BaseModel):
    id: str

class DiagramCommand(BaseModel):
    type: Literal["ADD_NODE", "ADD_EDGE", "DELETE_NODE", "MOVE_NODE"]
    payload: AddNodePayload | AddEdgePayload | DeleteNodePayload

class DiagramCommandRequest(BaseModel):
    prompt: str
    policy_id: str
    current_diagram_json: str  # snapshot actual del modelo GoJS para dar contexto al LLM

class DiagramCommandResponse(BaseModel):
    commands: list[DiagramCommand]
    explanation: str            # explicación en lenguaje natural de lo que se hará
```

### 4.2 Servicio con LangChain y Structured Output

```python
# app/features/diagram/service.py
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from app.features.diagram.schemas import DiagramCommandResponse
from app.core.config import settings

SYSTEM_PROMPT = """
Eres un asistente experto en diseño de flujos de trabajo (BPM).
Recibes el estado actual de un diagrama en formato JSON de GoJS y un prompt en lenguaje natural.
Tu tarea es devolver una lista de comandos estructurados para modificar el diagrama.
Responde ÚNICAMENTE con el JSON que cumple el schema indicado. Sin explicaciones adicionales fuera del campo 'explanation'.
"""

async def generate_diagram_commands(
    prompt: str,
    current_diagram_json: str,
) -> DiagramCommandResponse:
    llm = ChatOpenAI(
        model=settings.LLM_MODEL,       # "gpt-4o" o "gpt-4o-mini"
        temperature=0,                   # Determinismo máximo para comandos estructurados
        api_key=settings.OPENAI_API_KEY,
    )

    # Structured output — LangChain fuerza al LLM a devolver el schema Pydantic
    structured_llm = llm.with_structured_output(DiagramCommandResponse)

    prompt_template = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("human", "Diagrama actual:\n{diagram}\n\nInstrucción del administrador:\n{prompt}"),
    ])

    chain = prompt_template | structured_llm
    return await chain.ainvoke({"diagram": current_diagram_json, "prompt": prompt})
```

### 4.3 Router

```python
# app/features/diagram/router.py
from fastapi import APIRouter, Depends
from app.core.security import verify_internal_token
from app.features.diagram.schemas import DiagramCommandRequest, DiagramCommandResponse
from app.features.diagram import service

router = APIRouter(prefix="/diagram", tags=["diagram"])

@router.post(
    "/command",
    response_model=DiagramCommandResponse,
    dependencies=[Depends(verify_internal_token)],
)
async def generate_command(body: DiagramCommandRequest) -> DiagramCommandResponse:
    return await service.generate_diagram_commands(body)
```

---

## 5. Endpoint 2: `POST /ocr/extract`

Recibe una imagen (upload multipart) y extrae texto estructurado. Útil para digitalizar formularios físicos o documentos escaneados adjuntos a un ticket.

### 5.1 Schemas

```python
# app/features/ocr/schemas.py
from pydantic import BaseModel

class OcrResult(BaseModel):
    raw_text: str
    structured_fields: dict[str, str]  # campos clave extraídos por el LLM post-OCR
    confidence: float                  # 0.0 - 1.0
```

### 5.2 Servicio: OCR + Enriquecimiento con LLM

El flujo es en dos pasos: primero extracción de texto crudo con Tesseract/Vision, luego parsing semántico con el LLM.

```python
# app/features/ocr/service.py
from PIL import Image
import pytesseract
import io
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from app.features.ocr.schemas import OcrResult

async def extract_from_image(image_bytes: bytes, field_hints: list[str]) -> OcrResult:
    # Paso 1: OCR con Tesseract
    image = Image.open(io.BytesIO(image_bytes))
    raw_text = pytesseract.image_to_string(image, lang="spa+eng")

    # Paso 2: Enriquecimiento semántico con LLM
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    structured = llm.with_structured_output(dict)

    prompt = ChatPromptTemplate.from_messages([
        ("system", "Extrae los siguientes campos del texto OCR: {fields}. Devuelve solo JSON."),
        ("human", "{raw_text}"),
    ])

    chain = prompt | structured
    fields = await chain.ainvoke({"fields": field_hints, "raw_text": raw_text})

    return OcrResult(raw_text=raw_text, structured_fields=fields, confidence=0.85)
```

### 5.3 Router

```python
# app/features/ocr/router.py
from fastapi import APIRouter, Depends, UploadFile, File, Form
from app.core.security import verify_internal_token
from app.features.ocr.schemas import OcrResult
from app.features.ocr import service
import json

router = APIRouter(prefix="/ocr", tags=["ocr"])

@router.post(
    "/extract",
    response_model=OcrResult,
    dependencies=[Depends(verify_internal_token)],
)
async def extract_text(
    file: UploadFile = File(...),
    field_hints: str = Form(default="[]"),   # JSON array de campos esperados
) -> OcrResult:
    image_bytes = await file.read()
    hints = json.loads(field_hints)
    return await service.extract_from_image(image_bytes, hints)
```

---

## 6. Configuración y Variables de Entorno

```python
# app/core/config.py
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    INTERNAL_SECRET: str          # Compartido con flow-backend
    OPENAI_API_KEY: str
    LLM_MODEL: str = "gpt-4o-mini"
    ENVIRONMENT: str = "development"

    class Config:
        env_file = ".env"

settings = Settings()
```

```env
# .env.example
INTERNAL_SECRET=supersecret_shared_with_spring
OPENAI_API_KEY=sk-...
LLM_MODEL=gpt-4o-mini
ENVIRONMENT=production
```

---

## 7. Integración con Spring Boot (`flow-backend`)

Spring Boot actúa como proxy autenticado. El servicio que hace la llamada interna es el equivalente en Java de este flujo:

```
AiProxyService (Spring)
  → Valida JWT del usuario (ya hecho por Spring Security — ver flow-backend/specs/ARCHITECTURE.md)
  → Verifica que usuario es ADMINISTRADOR y hostAdminId de la política
  → POST http://ai-service:8000/diagram/command
       Header: X-Internal-Token: ${INTERNAL_SECRET}
       Body: { prompt, policy_id, current_diagram_json }
  → Retorna DiagramCommandResponse al controller Spring
  → El controller lo reenvía al frontend
     Opcionalmente lo publica en /topic/diagram/{policyId} vía STOMP
     para que todos los admins vean el cambio en tiempo real
```

Esta mediación es la que garantiza que ningún usuario no autorizado puede invocar el LLM directamente.
