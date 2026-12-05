import os

from fastapi.testclient import TestClient

os.environ["ENVIRONMENT"] = "test"

from app.main import app

client = TestClient(app)


def test_readiness_endpoint_includes_dependency_statuses(monkeypatch):
    checked_urls = []

    async def fake_service_available(url: str):
        checked_urls.append(url)
        return True, "ok"

    import app.routers.health as health_module
    monkeypatch.setattr(health_module, "_service_available", fake_service_available)

    res = client.get("/ready")
    assert res.status_code == 200
    body = res.json()
    assert body["service"] == "literature"
    assert "dependencies" in body
    assert body["dependencies"]["postgresql"]["status"] == "ok"
    assert body["dependencies"]["orchestrator"]["status"] == "ok"
    assert checked_urls == [
        f"{health_module.settings.search_service_url.rstrip('/')}/healthz",
        f"{health_module.settings.kg_service_url.rstrip('/')}/api/v1/graph/health",
    ]


def test_readiness_endpoint_succeeds_when_all_dependencies_are_available(monkeypatch):
    async def fake_service_available(url: str):
        return True, "ok"

    import app.routers.health as health_module
    monkeypatch.setattr(health_module, "_service_available", fake_service_available)

    res = client.get("/ready")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["ready"] is True
    assert body["dependencies"]["postgresql"]["status"] == "ok"
    assert body["dependencies"]["search_service"]["status"] == "ok"
    assert body["dependencies"]["kg_service"]["status"] == "ok"
    assert body["dependencies"]["orchestrator"]["status"] == "ok"


def test_readiness_endpoint_fails_when_external_services_unavailable(monkeypatch):
    async def fake_service_available(url: str):
        return False, "connection refused"

    import app.routers.health as health_module
    monkeypatch.setattr(health_module, "_service_available", fake_service_available)

    res = client.get("/ready")
    assert res.status_code == 503
    body = res.json()
    assert body["status"] == "fail"
    assert body["dependencies"]["search_service"]["status"] == "fail"
    assert body["dependencies"]["kg_service"]["status"] == "fail"


def test_lifespan_retries_postgres_initialization_on_transient_failure(monkeypatch):
    import asyncio
    from fastapi import FastAPI
    import app.core.lifespan as lifespan_module

    attempts = {"count": 0}
    ensured = {"called": False}
    closed = {"called": False}
    started = {"called": False}
    stopped = {"called": False}

    async def fake_init_pool(_settings):
        attempts["count"] += 1
        if attempts["count"] < 2:
            raise OSError("postgres still starting")

    async def fake_ensure_schema():
        ensured["called"] = True
        return True

    async def fake_close():
        closed["called"] = True

    async def fake_start():
        started["called"] = True

    async def fake_stop():
        stopped["called"] = True

    async def fake_sleep(_delay):
        return None

    monkeypatch.setattr(lifespan_module.settings, "environment", "development")
    monkeypatch.setattr(lifespan_module.postgres_manager, "init_pool", fake_init_pool)
    monkeypatch.setattr(lifespan_module.postgres_manager, "ensure_schema", fake_ensure_schema)
    monkeypatch.setattr(lifespan_module.postgres_manager, "close", fake_close)
    monkeypatch.setattr(lifespan_module.orchestrator, "start", fake_start)
    monkeypatch.setattr(lifespan_module.orchestrator, "stop", fake_stop)
    monkeypatch.setattr(lifespan_module.asyncio, "sleep", fake_sleep)

    async def run():
        async with lifespan_module.lifespan(FastAPI()):
            pass

    asyncio.run(run())
    assert attempts["count"] == 2
    assert ensured["called"] is True
    assert started["called"] is True
    assert stopped["called"] is True
    assert closed["called"] is True
