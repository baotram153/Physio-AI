from fastapi import FastAPI

from app.api.v1 import api_router
from app.core.config import Settings, get_settings
from app.schemas.health import HealthResponse


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(
        title="Physio-AI API",
        version="0.1.0",
        openapi_url=None if settings.is_production else "/api/v1/openapi.json",
        docs_url=None if settings.is_production else "/api/v1/docs",
        redoc_url=None,
    )
    app.include_router(api_router, prefix="/api/v1")

    @app.get("/api/health", response_model=HealthResponse, tags=["health"])
    async def health() -> HealthResponse:
        return HealthResponse(status="ok", environment=settings.environment)

    return app


app = create_app()
