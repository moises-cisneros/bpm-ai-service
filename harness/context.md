# context.md — bpm-ai-service

**Proyecto:** FlowGov — Motor de Políticas de Negocio con IA  
**Repositorio:** `bpm-ai-service`  
**Rol en el ecosistema:** Orquestador IA · Servidor MCP · Procesador de Voz y NLP

---

## ¿Qué hace este repositorio?

`bpm-ai-service` es el microservicio Python/FastAPI que concentra **toda la inteligencia artificial del sistema FlowGov**. Actúa como puente entre los modelos de lenguaje (LLMs), los modelos de voz (Whisper) y el backend transaccional (bpm-backend).

## Casos de Uso que Resuelve

| Caso de Uso | Actor | Descripción |
|---|---|---|
| CU-03 | Administrador | Interpretar comandos de voz/texto para operar el editor de diagrama GoJS |
| CU-13 | Funcionario | Llenar formulario automáticamente desde grabación de audio |
| CU-14 | Cliente | Describir necesidad por voz → sistema asigna política automáticamente |
| CU-15 | Administrador | Generar reporte describiendo la consulta en lenguaje natural |
| CU-17 | Administrador | Predicciones inteligentes (integración con ml-service TensorFlow) |

## Posición en la Arquitectura

```
bpm-web (Angular)          bpm_mobile_flutter
    │                           │
    │  HTTP                     │  HTTP
    ▼                           ▼
bpm-ai-service (FastAPI) ────────────────────────────┐
    │                                                │
    │  HTTP (MCP Tools)                              │
    ▼                                                │
bpm-backend (Spring Boot)                           │
    │                                                │
    │  MongoDB                                       │
    ▼                                            ml-service
MongoDB Atlas                                  (TensorFlow)
```

## Modelos de IA Utilizados

| Modelo | Proveedor | Uso |
|---|---|---|
| `gpt-4o` | OpenAI | Form fill, clasificación de política, generación de queries, diagram intent |
| `whisper-1` | OpenAI | Speech-to-Text (transcripción de audio en español) |
| TensorFlow (via ml-service) | Externo | Predicción de demoras, anomalías, prioridades |

## Principio de Diseño Principal

> **La IA es asistiva, no autónoma.** El sistema sugiere y pre-llena; el usuario siempre tiene la última palabra. Ningún pipeline de IA realiza escrituras directas en la base de datos sin confirmación humana.

## Fronteras del Servicio

### ✅ Este servicio ES responsable de

- Transcribir audio con Whisper (especificando `language="es"` para mayor precisión).
- Orquestar llamadas a LLMs con contexto correcto (prompts versionados en `app/prompts/*.md`).
- Generar y validar el output JSON estructurado de los LLMs (hasta 2 reintentos con Pydantic).
- Consumir MCPs del backend para obtener datos de contexto.
- Exponer sus propias herramientas como servidor MCP.

### ❌ Este servicio NO es responsable de

- Persistir datos en MongoDB → lo hace `bpm-backend`.
- Autenticar usuarios o validar JWT de usuario → lo hace `bpm-backend`.
- Entrenar modelos ML → lo hace el `ml-service` separado.
- Renderizar UI → lo hace `bpm-web` o `bpm_mobile_flutter`.
- Gestionar la edición de documentos → OnlyOffice y `bpm-backend` gestionan eso.

## Stack de Dependencias

```
fastapi==0.111.x
pydantic-settings==2.x
httpx==0.27.x          # Cliente HTTP async para MCPs del backend (no requests sync)
openai==1.x            # SDK OpenAI (Whisper + GPT-4o)
langchain==0.2.x       # Orquestación de prompts y chains
python-dotenv==1.x
pytest==8.x
```

## Restricción de Desarrollo (RNF)

**IMPORTANTE:** Para garantizar la integridad de datos en MongoDB (Schema-on-read), el equipo de IA NO debe iniciar la integración de funcionalidades sin antes recibir o generar el documento oficial de contrato de API (`api-ai.md`). Este documento basado en Swagger/OpenAPI actúa como la única barrera real de validación de datos en el intercambio con el backend y el frontend.
