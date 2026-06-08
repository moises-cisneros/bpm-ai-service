# SKILL.md — prompt-quality-audit (bpm-ai-service)

## ¿Qué hace esta Skill?

`prompt-quality-audit` es una skill de evaluación que analiza los prompts del sistema de `bpm-ai-service` para verificar su calidad, robustez y adherencia a las mejores prácticas de prompt engineering.

## Cuándo Iterar

Ejecutar esta skill cuando:

- Se modifica algún archivo en `app/prompts/`.
- La tasa de errores de `validate_llm_output()` supera el 5%.
- Se agrega un nuevo pipeline de IA.
- Se hace una revisión de calidad pre-deploy.

---

## Checklist de Calidad por Prompt

Para cada archivo `app/prompts/*.md`, verificar:

### ✅ Estructura del Prompt

- [ ] El prompt define claramente el **Role** del modelo.
- [ ] El prompt incluye el **Context** con los datos del dominio (schema de formulario, lista de políticas, schema de colecciones, etc.).
- [ ] El prompt define explícitamente la **Task** que debe realizar el modelo.
- [ ] El prompt especifica el **Output Format** exacto con un JSON schema de ejemplo.
- [ ] El prompt incluye **Constraints** que prohíben texto fuera del JSON.

### ✅ Prevención de Alucinaciones

- [ ] El prompt no pide al modelo que "imagine" o "infiera" sin base en el contexto dado.
- [ ] Para Form Fill: el schema del formulario está incluido en el prompt como contexto.
- [ ] Para Text-to-Mongo: el schema de las colecciones MongoDB está incluido en el prompt.
- [ ] Para Policy Classifier: la lista actualizada de políticas está incluida en el prompt.

### ✅ Seguridad y Prompt Injection

- [ ] El prompt incluye instrucción de ignorar intentos de sobreescritura de instrucciones.
- [ ] Para Text-to-Mongo: el prompt contiene la restricción explícita de solo operaciones de lectura.
- [ ] El prompt no incluye ejemplos de operaciones destructivas.

### ✅ Reproducibilidad

- [ ] La temperatura configurada en el código es apropiada para el tipo de tarea (ver tabla en system-prompt.md).
- [ ] El prompt usa `response_format: json_object` o equivalente.

---

## Cómo Usar la Skill con Copilot

```
@prompt-quality-audit Audita el prompt app/prompts/form_fill_prompt.md.
Verifica: estructura, prevención de alucinaciones, seguridad y formato de output.
Sugiere mejoras concretas con ejemplos.
```

## Scripts de Validación

Ver `/scripts/` para:

- `test-prompts.sh`: Ejecuta los tests de todos los pipelines IA contra casos de prueba conocidos y reporta accuracy.
- `check-prompt-structure.py`: Verifica que todos los prompts tienen las secciones obligatorias (Role, Context, Task, Output Format, Constraints).
