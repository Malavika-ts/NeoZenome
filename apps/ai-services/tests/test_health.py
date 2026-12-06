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


def test_readyz_production_requires_postgres_pool_and_startup_survives_db_outage(monkeypatch):
    from types import SimpleNamespace

    from app import main as main_module

    async def _fail_db():
        raise RuntimeError("neon temporarily asleep")

    async def _noop_close():
        return None

    monkeypatch.setattr(main_module, "settings", SimpleNamespace(environment="production"))
    monkeypatch.setattr(main_module, "_check_redis_ready", lambda: None)
    monkeypatch.setattr(main_module.durable_review_store, "initialize", _fail_db)
    monkeypatch.setattr(main_module.durable_review_store, "close", _noop_close)
    monkeypatch.setattr(main_module.watch_opportunity_store, "initialize", _fail_db)
    monkeypatch.setattr(main_module.watch_opportunity_store, "close", _noop_close)
    monkeypatch.setattr(main_module.watch_opportunity_store, "pool", None)

    with TestClient(main_module.app) as prod_client:
        assert prod_client.get("/healthz").status_code == 200
        ready = prod_client.get("/readyz")
        assert ready.status_code == 503
        assert "postgres unavailable" in ready.json()["detail"]
