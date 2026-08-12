from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app


def test_health_endpoint(monkeypatch) -> None:
    monkeypatch.setenv("APP_NAME", "orcamento-portal-api")
    get_settings.cache_clear()
    client = TestClient(create_app())

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "app": "orcamento-portal-api"}
    get_settings.cache_clear()
