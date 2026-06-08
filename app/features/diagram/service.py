from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from app.features.diagram.schemas import DiagramCommandRequest, DiagramCommandResponse

SYSTEM_PROMPT = """
Eres un asistente experto en diseno de flujos de trabajo (BPM).
Recibes el estado actual de un diagrama GoJS en JSON y una instruccion en lenguaje natural.

DEPARTAMENTOS DISPONIBLES EN ESTA POLITICA (usa UNICAMENTE estos IDs):
{departments_list}

REGLA CRITICA: En cada comando add_node, el campo departmentId debe coincidir exactamente
con uno de los departmentId listados arriba. Esta prohibido inventar IDs.

Responde unicamente con JSON valido del schema indicado.
"""


class DiagramService:
    def __init__(self, llm: ChatOpenAI):
        self.llm = llm

    async def generate_diagram_commands(
        self,
        request: DiagramCommandRequest,
    ) -> DiagramCommandResponse:
        departments_list = "\n".join(
            f'- nodeId: "{dept.node_id}" | departmentId: "{dept.department_id}"'
            for dept in request.available_departments
        )

        structured_llm = self.llm.with_structured_output(DiagramCommandResponse)

        prompt_template = ChatPromptTemplate.from_messages(
            [
                ("system", SYSTEM_PROMPT),
                (
                    "human",
                    "Diagrama actual:\n{diagram}\n\nInstruccion del administrador:\n{prompt}",
                ),
            ]
        )

        chain = prompt_template | structured_llm
        result = await chain.ainvoke(
            {
                "departments_list": departments_list,
                "diagram": request.current_diagram_json,
                "prompt": request.prompt,
            }
        )

        valid_department_ids = {
            dept.department_id for dept in request.available_departments
        }
        for command in result.commands:
            if command.action == "add_node":
                if command.department_id not in valid_department_ids:
                    raise ValueError("Model returned an invalid departmentId")

        return result
