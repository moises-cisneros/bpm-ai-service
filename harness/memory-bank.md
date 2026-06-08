# memory-bank.md — bpm-ai-service

**Repositorio:** `bpm-ai-service`  
**Última actualización:** Junio 2026

---

## 🧠 Decisiones Arquitectónicas Registradas

### ADR-AI-001: Prompts como archivos Markdown versionados en git

- **Decisión:** Los system prompts de cada pipeline IA se almacenan en `app/prompts/*.md` y se cargan dinámicamente en runtime. No están hardcodeados en el código Python.
- **Razón:** Los prompts son el alma del sistema IA. Deben ser iterables rápidamente sin ciclos de deploy. Versionarlos en git permite auditar la evolución de la calidad de respuestas.
- **Trade-off:** Requiere recarga del servicio para aplicar cambios de prompt (o implementar recarga dinámica en futuro).
- **Estado:** ✅ Activo

### ADR-AI-002: Validación de output LLM obligatoria antes de retornar

- **Decisión:** Todo JSON retornado por el LLM pasa por `validate_llm_output()` que intenta parsear el JSON en el schema Pydantic esperado con hasta 2 reintentos.
- **Razón:** Los LLMs ocasionalmente retornan JSON malformado o con texto adicional. Sin validación, el sistema retornaría errores 500 al cliente en casos que el LLM simplemente tuvo un output imperfecto.
- **Trade-off:** Añade latencia de 1-3ms por validación. Aceptable.
- **Estado:** ✅ Activo

### ADR-AI-003: BackendMcpClient usa httpx async (no requests sync)

- **Decisión:** Las llamadas al backend para consumir MCPs usan `httpx.AsyncClient` en lugar de `requests`.
- **Razón:** FastAPI es un framework async. Usar `requests` sync dentro de un endpoint async bloquea el event loop, degradando el throughput bajo carga.
- **Estado:** ✅ Activo

### ADR-AI-004: No hay acceso directo a MongoDB desde el AI Service

- **Decisión:** El AI Service nunca conecta directamente a MongoDB. Toda lectura de datos va a través de los MCP Tools del backend.
- **Razón:** Separación de responsabilidades. El backend es el único dueño de los datos. Esto evita que la lógica de autorización se duplique en el AI Service.
- **Trade-off:** Añade una capa de latencia HTTP en cada request que necesita datos del BD.
- **Estado:** ✅ Activo

### ADR-AI-005: QuerySanitizer para Text-to-Mongo — lista blanca de operadores

- **Decisión:** Antes de ejecutar cualquier pipeline MongoDB generado por el LLM, `QuerySanitizer` verifica que todos los stages sean de la lista blanca: `$match`, `$group`, `$sort`, `$project`, `$lookup`, `$unwind`, `$limit`, `$skip`, `$count`.
- **Razón:** Un LLM podría ser manipulado (prompt injection) para generar un pipeline destructivo. La sanitización es la última línea de defensa.
- **Estado:** ✅ Activo

---

## 📚 Aprendizajes y Patrones Validados

### Prompting para Form Fill

- **Patrón exitoso:** Incluir el schema completo del formulario como JSON en el system prompt mejora drásticamente la extracción de campos. El LLM entiende mejor los tipos de campo cuando se le da el schema explícito.
- **Gotcha:** Si el prompt no incluye ejemplos few-shot del formato de salida, el LLM frecuentemente añade texto explicativo fuera del JSON. **Solución:** Agregar "Responde ÚNICAMENTE con JSON válido, sin texto adicional" al final del system prompt.

### Whisper — Idioma y Calidad de Audio

- **Aprendizaje:** Especificar `language="es"` en la llamada a Whisper mejora la precisión en audio en español. Por defecto, Whisper auto-detecta el idioma, lo que introduce latencia adicional.
- **Gotcha:** Audios con ruido de fondo > 40dB degradan la transcripción. **Solución:** Filtro de silencio y compresión de audio en `audio_utils.py` antes de enviar a Whisper.

### Clasificación de Política — Threshold de Confianza

- **Patrón:** Si el score de confianza del LLM es < 0.8, activar el flujo de aprobación humana (`requiresHumanApproval: true`). Si es < 0.5, no asignar política y pedir más información al cliente.
- **Aprendizaje:** El LLM tiende a sobreestimar su confianza. Calibrar el threshold empíricamente con datos reales de producción.

### Text-to-Mongo — Context Engineering

- **Patrón:** El prompt de Text-to-Mongo debe incluir el schema de las colecciones relevantes (field names y types) para que el LLM genere fields correctos. Sin schema, el LLM inventa nombres de campos.
- **Referencia:** Ver `app/prompts/text_to_mongo_prompt.md` para la plantilla actual.

---

## 📊 Evolución de Prompts

| Versión | Pipeline | Cambio | Resultado |
|---|---|---|---|
| v1.0 | form_fill | Prompt básico sin schema | Precisión ~60%, muchos campos vacíos |
| v1.1 | form_fill | Añadido schema JSON + few-shot | Precisión ~85% |
| v1.2 | form_fill | Añadido instrucción de formato estricto | Precisión ~92%, sin texto extra |
| v1.0 | text_to_mongo | Sin schema de colecciones | Campos inventados en pipeline |
| v1.1 | text_to_mongo | Schema de colecciones en context | Pipeline ejecutable en 80% de casos |

---

## ⚠️ Deuda Técnica y Notas Pendientes

- [ ] **Caching de prompts:** Los prompts se leen de disco en cada request. Implementar caché en memoria con invalidación por modificación de archivo.
- [ ] **Streaming de respuestas:** Para Form Fill, implementar SSE (Server-Sent Events) para mostrar los campos llenos progresivamente en lugar de esperar la respuesta completa.
- [ ] **Retry con backoff exponencial** en llamadas a OpenAI (manejo de rate limits).
- [ ] **Métricas de calidad:** Log de confidence scores de clasificación de política para monitoreo y ajuste de thresholds.
- [ ] **Evaluación automática de prompts:** Script que ejecuta casos de prueba conocidos contra los prompts y reporta accuracy. Crucial para detectar regresiones al actualizar prompts.
