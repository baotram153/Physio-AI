from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_health_returns_ok() -> None:
    client = TestClient(create_app())
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "environment" in body


def test_dev_serves_openapi_docs_and_schema() -> None:
    client = TestClient(create_app(Settings(_env_file=None)))
    assert client.get("/api/v1/docs").status_code == 200
    assert client.get("/api/v1/openapi.json").status_code == 200


def test_production_disables_docs_and_schema() -> None:
    client = TestClient(
        create_app(
            Settings(
                _env_file=None,
                environment="production",
                session_secret="a-real-production-secret",
            )
        )
    )
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/v1/docs").status_code == 404
    assert client.get("/api/v1/openapi.json").status_code == 404
