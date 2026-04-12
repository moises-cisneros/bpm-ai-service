import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.core.llm_client import get_chat_llm
from app.features.ocr.schemas import OcrResult
from app.features.ocr.service import OcrService

router = APIRouter(prefix="/ocr", tags=["ocr"])


def get_ocr_service(llm=Depends(get_chat_llm)) -> OcrService:
    return OcrService(llm=llm)


@router.post("/extract", response_model=OcrResult)
async def extract_text(
    file: UploadFile = File(...),
    field_hints: str = Form(default="[]"),
    service: OcrService = Depends(get_ocr_service),
) -> OcrResult:
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Uploaded file must be an image",
        )

    try:
        hints_payload = json.loads(field_hints)
        hints = [str(item) for item in hints_payload]
    except (json.JSONDecodeError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="field_hints must be a valid JSON array",
        ) from exc

    image_bytes = await file.read()
    return await service.extract_from_image(image_bytes=image_bytes, field_hints=hints)
