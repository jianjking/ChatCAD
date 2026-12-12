from __future__ import annotations

import os
from dataclasses import dataclass

import httpx

from app.services.secure_store import CredentialStoreError, get_api_key


DOUBAO_PROVIDER = "火山方舟"
DOUBAO_MODEL = "doubao-seed-2-1-lite-260915"
DOUBAO_MODEL_LABEL = "Doubao-Seed-2.1-lite"
DOUBAO_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"


@dataclass(frozen=True)
class RuntimeLLMSettings:
    api_key: str
    base_url: str
    model: str
    source: str


def resolve_runtime_settings() -> RuntimeLLMSettings | None:
    try:
        stored_key = get_api_key()
    except CredentialStoreError:
        env_key = os.getenv("LLM_API_KEY", "").strip()
        env_base = os.getenv("LLM_BASE_URL", "").strip().rstrip("/")
        env_model = os.getenv("LLM_MODEL", "").strip()
        if env_key and env_base and env_model:
            return RuntimeLLMSettings(env_key, env_base, env_model, "environment")
        raise
    if stored_key:
        return RuntimeLLMSettings(stored_key, DOUBAO_BASE_URL, DOUBAO_MODEL, "credential-manager")
    env_key = os.getenv("LLM_API_KEY", "").strip()
    env_base = os.getenv("LLM_BASE_URL", "").strip().rstrip("/")
    env_model = os.getenv("LLM_MODEL", "").strip()
    if env_key and env_base and env_model:
        return RuntimeLLMSettings(env_key, env_base, env_model, "environment")
    return None


def public_status() -> dict:
    try:
        settings = resolve_runtime_settings()
    except CredentialStoreError as exc:
        return {"configured": False, "storage_available": False, "status": "storage-error", "error": str(exc), "provider": DOUBAO_PROVIDER, "model": DOUBAO_MODEL_LABEL, "base_url": DOUBAO_BASE_URL}
    return {"configured": settings is not None, "storage_available": True, "status": "configured" if settings else "unconfigured", "provider": DOUBAO_PROVIDER, "model": DOUBAO_MODEL_LABEL, "base_url": DOUBAO_BASE_URL, "source": settings.source if settings else None}


def test_connection(api_key: str | None = None) -> dict:
    key = api_key.strip() if api_key and api_key.strip() else ""
    if not key:
        try:
            settings = resolve_runtime_settings()
        except CredentialStoreError as exc:
            return {"success": False, "status": "storage-error", "message": str(exc)}
        key = settings.api_key if settings else ""
    if not key:
        return {"success": False, "status": "unconfigured", "message": "请先输入 API Key"}
    try:
        response = httpx.post(
            f"{DOUBAO_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={
                "model": DOUBAO_MODEL,
                "messages": [{"role": "user", "content": "请只回复 OK"}],
                "max_tokens": 8,
                "temperature": 0,
                "thinking": {"type": "disabled"},
            },
            timeout=30,
            trust_env=False,
        )
        response.raise_for_status()
    except httpx.TimeoutException:
        return {"success": False, "status": "failed", "message": "连接超时，请检查网络后重试"}
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        if status in {401, 403}:
            message = "鉴权失败，请检查 API Key 是否有效"
        elif status == 429:
            message = "服务暂时限流，请稍后重试"
        elif status == 404:
            message = "模型不可用或接口地址不正确"
        else:
            message = f"火山方舟返回 HTTP {status}"
        return {"success": False, "status": "failed", "message": message}
    except httpx.RequestError:
        return {"success": False, "status": "failed", "message": "网络连接失败，请检查网络后重试"}
    return {"success": True, "status": "connected", "message": "连接成功，豆包模型已响应"}
