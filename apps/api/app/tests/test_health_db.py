from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.main import create_app
from app.routers import health


def test_health_db_endpoint_ok(monkeypatch) -> None:
    monkeypatch.setattr(health, "test_database_connection", lambda: None)
    get_settings.cache_clear()
    client = TestClient(create_app())

    response = client.get("/api/health/db")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}
    get_settings.cache_clear()


def test_health_db_endpoint_error_is_sanitized(monkeypatch) -> None:
    def fail() -> None:
        raise SQLAlchemyError("secret connection detail")

    monkeypatch.setattr(health, "test_database_connection", fail)
    get_settings.cache_clear()
    client = TestClient(create_app())

    response = client.get("/api/health/db")

    assert response.status_code == 503
    assert response.json() == {"detail": "database_unavailable"}
    get_settings.cache_clear()
