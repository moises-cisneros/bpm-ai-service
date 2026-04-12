import io

import pytesseract
from PIL import Image
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from app.core.config import settings
from app.features.ocr.schemas import OcrResult, OcrSemanticFields


class OcrService:
    def __init__(self, llm: ChatOpenAI):
        self.llm = llm
        if settings.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd

    async def extract_from_image(self, image_bytes: bytes, field_hints: list[str]) -> OcrResult:
        image = Image.open(io.BytesIO(image_bytes))
        raw_text = pytesseract.image_to_string(image, lang="spa+eng")

        structured_llm = self.llm.with_structured_output(OcrSemanticFields)
        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "Extrae semanticamente los campos solicitados y devuelve solo JSON.",
                ),
                (
                    "human",
                    "Campos esperados: {fields}\n\nTexto OCR:\n{raw_text}",
                ),
            ]
        )

        chain = prompt | structured_llm
        extraction = await chain.ainvoke({"fields": field_hints, "raw_text": raw_text})

        non_empty_values = sum(1 for value in extraction.structured_fields.values() if value)
        total_values = len(extraction.structured_fields) or 1
        confidence = non_empty_values / total_values

        return OcrResult(
            raw_text=raw_text,
            structured_fields=extraction.structured_fields,
            confidence=round(confidence, 2),
        )
