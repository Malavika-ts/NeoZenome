from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    res = client.get("/healthz")
    assert res.status_code == 200
    assert res.json()["service"] == "ai-services"


def test_readyz_healthy(monkeypatch):
    from app import main as main_module

    monkeypatch.setattr(main_module, "_check_redis_ready", lambda: None)
    res = client.get("/readyz")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ready"
    assert body["service"] == "ai-services"
    assert body["checks"]["redis"] == "ok"


def test_readyz_unavailable_returns_503(monkeypatch):
    from app import main as main_module

    def _fail():
        raise ConnectionError("redis down")

    monkeypatch.setattr(main_module, "_check_redis_ready", _fail)
    res = client.get("/readyz")
    assert res.status_code == 503
