from fastapi import Depends, FastAPI

from app.api.api_v1 import router as api_v1_router
from app.core.config import settings
from app.core.security import verify_internal_token
from app.features.diagram.router import router as diagram_router
from app.features.ocr.router import router as ocr_router

app = FastAPI(
    title=settings.project_name,
    debug=settings.debug,
    dependencies=[Depends(verify_internal_token)],
)


@app.get("/")
async def root():
    return {"message": "Hello World"}


app.include_router(api_v1_router)
app.include_router(diagram_router)
app.include_router(ocr_router)