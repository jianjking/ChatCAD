from __future__ import annotations

import httpx
from fastapi.testclient import TestClient

import app.main as main
from app.main import app
from app.services import settings


def test_settings_status_never_returns_api_key(monkeypatch):
    secret = "unit-test-key"
    monkeypatch.setattr(settings, "get_api_key", lambda: secret)
    response = TestClient(app).get("/api/settings/status", headers={"origin": "http://127.0.0.1:5173"})
    assert response.status_code == 200
    body = response.json()
    assert body["configured"] is True
    assert secret not in response.text
    assert "api_key" not in body


def test_settings_origin_is_local_only():
    response = TestClient(app).get("/api/settings/status", headers={"origin": "https://evil.example"})
    assert response.status_code == 403


def test_test_connection_calls_real_ark_endpoint_and_maps_auth_error(monkeypatch):
    calls: list[dict] = []

    def fake_post(url, **kwargs):
        calls.append({"url": url, **kwargs})
        return httpx.Response(401, json={"error": {"message": "unauthorized"}}, request=httpx.Request("POST", url))

    monkeypatch.setattr(settings.httpx, "post", fake_post)
    response = TestClient(app).post(
        "/api/settings/test",
        headers={"origin": "http://localhost:5173"},
        json={"api_key": "unit-test-key"},
    )
    assert response.status_code == 200
    assert response.json() == {"success": False, "status": "failed", "message": "鉴权失败，请检查 API Key 是否有效"}
    assert calls[0]["url"] == "https://ark.cn-beijing.volces.com/api/v3/chat/completions"
    assert calls[0]["json"]["model"] == "doubao-seed-2-1-lite-260915"
    assert calls[0]["headers"]["Authorization"] == "Bearer unit-test-key"
    assert "unit-test-key" not in response.text


def test_save_and_delete_use_secure_store_without_returning_key(monkeypatch):
    saved: list[str] = []
    monkeypatch.setattr(main, "set_api_key", lambda value: saved.append(value))
    monkeypatch.setattr(main, "delete_api_key", lambda: saved.clear())
    monkeypatch.setattr(main, "public_status", lambda: {
        "configured": bool(saved),
        "storage_available": True,
        "status": "configured" if saved else "unconfigured",
        "provider": "火山方舟",
        "model": "Doubao-Seed-2.1-lite",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "source": "credential-manager" if saved else None,
    })
    client = TestClient(app)
    save = client.post(
        "/api/settings/save",
        headers={"origin": "http://localhost:5173"},
        json={"api_key": "unit-test-key"},
    )
    assert save.status_code == 200
    assert save.json()["configured"] is True
    assert "unit-test-key" not in save.text
    delete = client.delete("/api/settings/key", headers={"origin": "http://localhost:5173"})
    assert delete.status_code == 200
    assert delete.json()["configured"] is False

