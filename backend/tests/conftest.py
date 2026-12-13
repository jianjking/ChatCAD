from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def isolate_windows_credential_manager(monkeypatch):
    """测试不读取用户真实 Credential Manager 密钥。"""
    monkeypatch.setattr("app.services.settings.get_api_key", lambda: None)
