from fastapi import APIRouter, Depends, HTTPException, status

from app.core.llm_client import get_chat_llm
from app.features.diagram.schemas import DiagramCommandRequest, DiagramCommandResponse
from app.features.diagram.service import DiagramService

router = APIRouter(prefix="/diagram", tags=["diagram"])


def get_diagram_service(llm=Depends(get_chat_llm)) -> DiagramService:
    return DiagramService(llm=llm)


@router.post("/command", response_model=DiagramCommandResponse)
async def generate_command(
    body: DiagramCommandRequest,
    service: DiagramService = Depends(get_diagram_service),
) -> DiagramCommandResponse:
    try:
        return await service.generate_diagram_commands(body)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
