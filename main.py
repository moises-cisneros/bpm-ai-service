from fastapi import FastAPI

from app.api.api_v1 import router as api_v1_router
from app.core.config import settings

app = FastAPI(title=settings.project_name, debug=settings.debug)


@app.get("/")
async def root():
    return {"message": "Hello World"}


app.include_router(api_v1_router)