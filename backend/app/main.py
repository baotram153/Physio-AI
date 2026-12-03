from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from app.api.v1 import api_router
from app.core.config import Settings, get_settings
from app.core.deps import ROLE_COOKIE, SESSION_COOKIE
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

    @app.exception_handler(HTTPException)
    async def http_exception_handler(
        request: Request, exc: HTTPException
    ) -> JSONResponse:
        """Default HTTPException behaviour plus a recovery guarantee: a 401
        clears the session cookies. Without this, a cookie whose Session row
        no longer exists (expired, revoked, or a reseeded database) would be
        replayed forever — the frontend middleware only checks cookie
        presence, so the user could never reach the login form again.

        The login route is exempt: a failed login attempt must never delete
        the caller's still-valid session cookies."""
        headers = dict(exc.headers or {})
        response = JSONResponse(
            {"detail": exc.detail}, status_code=exc.status_code, headers=headers
        )
        if exc.status_code == 401 and request.url.path != "/api/v1/auth/login":
            response.delete_cookie(SESSION_COOKIE, path="/")
            response.delete_cookie(ROLE_COOKIE, path="/")
        return response

    @app.get("/api/health", response_model=HealthResponse, tags=["health"])
    async def health() -> HealthResponse:
        return HealthResponse(status="ok", environment=settings.environment)

    return app


app = create_app()
