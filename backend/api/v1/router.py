from fastapi import APIRouter

from backend.api.v1 import incidents, analysis

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(incidents.router)
api_router.include_router(analysis.router)