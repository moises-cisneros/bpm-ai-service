from fastapi import APIRouter

router = APIRouter()

from . import api_v1  # noqa: E402,F401

router.include_router(api_v1.router)