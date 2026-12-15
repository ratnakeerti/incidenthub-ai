
from fastapi import FastAPI

from backend.api.health import router as health_router
from backend.api.v1.router import api_router
from backend.core.exception_handlers import (
    register_exception_handlers
)

app = FastAPI(
    title="IncidentHub AI",
    description="AI-powered incident management platform",
    version="0.2.0"
)

register_exception_handlers(app)

app.include_router(health_router)
app.include_router(api_router)


@app.get("/")
def root():
    return {"message": "Welcome to IncidentHub AI"}
