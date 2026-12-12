from __future__ import annotations

import json
import os
import re
from typing import Any, Dict

import httpx

from app.llm.prompt import CAD_SYSTEM_PROMPT, build_user_prompt, instruction_schema
from app.services.secure_store import CredentialStoreError
from app.services.settings import resolve_runtime_settings


class LLMConfigurationError(RuntimeError):
    pass


class LLMRequestError(RuntimeError):
    pass


class LLMOutputError(RuntimeError):
    pass


class LLMClient:
    """OpenAI-compatible JSON planner with explicit mode selection and retries."""

    def __init__(self) -> None:
        self.mode = os.getenv("LLM_MODE", "auto").strip().lower()
        self.base_url = os.getenv("LLM_BASE_URL", "").rstrip("/")
        self.api_key = os.getenv("LLM_API_KEY", "")
        self.model = os.getenv("LLM_MODEL", "")
        self.timeout = float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))
        self.max_retries = max(0, min(3, int(os.getenv("LLM_MAX_RETRIES", "2"))))
        self.last_usage: Dict[str, Any] | None = None
        self.storage_error = ""
        try:
            runtime = resolve_runtime_settings()
        except CredentialStoreError as exc:
            runtime = None
            self.storage_error = str(exc)
        if runtime:
            self.api_key = runtime.api_key
            self.base_url = runtime.base_url
            self.model = runtime.model
            self.runtime_source = runtime.source
        else:
            self.runtime_source = "none"

    @property
    def enabled(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)

    @property
    def effective_mode(self) -> str:
        if self.mode not in {"auto", "local-demo", "llm"}:
            raise LLMConfigurationError("LLM_MODE 只能是 auto、local-demo 或 llm")
        if self.mode == "local-demo":
            return "local-demo"
        if self.storage_error and not self.enabled:
            raise LLMConfigurationError(self.storage_error)
        configured = [bool(self.base_url), bool(self.api_key), bool(self.model)]
        if any(configured) and not all(configured):
            raise LLMConfigurationError("真实 LLM 配置不完整，需要同时设置 LLM_BASE_URL、LLM_API_KEY 和 LLM_MODEL")
        if self.mode == "llm" and not self.enabled:
            raise LLMConfigurationError("LLM_MODE=llm 但真实 LLM 配置缺失")
        return "llm" if self.enabled else "local-demo"

    def structured_instruction(self, user_message: str, model: Dict[str, Any] | None, conversation: list[dict[str, str]]) -> Dict[str, Any]:
        if self.effective_mode != "llm":
            raise LLMConfigurationError("当前不是真实 LLM 模式")
        user_prompt = build_user_prompt(user_message, model, conversation)
        last_error = ""
        for attempt in range(self.max_retries + 1):
            try:
                return self._request_once(user_prompt, last_error, include_response_format=attempt == 0)
            except LLMOutputError as exc:
                last_error = str(exc)
                if attempt >= self.max_retries:
                    raise
            except LLMRequestError:
                if attempt >= self.max_retries:
                    raise
        raise LLMOutputError("LLM 未返回有效 JSON")

    def _request_once(self, user_prompt: str, previous_error: str, include_response_format: bool) -> Dict[str, Any]:
        messages = [
            {"role": "system", "content": CAD_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]
        if previous_error:
            messages.append({"role": "user", "content": f"上一次输出未通过校验，错误是：{previous_error}。请只返回修正后的 JSON。"})
        payload: Dict[str, Any] = {
            "model": self.model,
            "temperature": 0,
            "messages": messages,
            "thinking": {"type": "disabled"},
        }
        if include_response_format:
            payload["response_format"] = {"type": "json_schema", "json_schema": {"name": "chatcad_instruction", "strict": True, "schema": instruction_schema()}}
        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json=payload,
                timeout=self.timeout,
                trust_env=False,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise LLMRequestError("LLM 请求超时") from exc
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status == 401:
                detail = "LLM 鉴权失败，请检查 LLM_API_KEY"
            elif status == 429:
                detail = "LLM 请求被限流，请稍后重试"
            else:
                detail = f"LLM 服务返回 HTTP {status}"
            raise LLMRequestError(detail) from exc
        except httpx.RequestError as exc:
            raise LLMRequestError(f"LLM 网络请求失败：{exc}") from exc
        try:
            response_payload = response.json()
            self.last_usage = response_payload.get("usage") if isinstance(response_payload.get("usage"), dict) else None
            content = response_payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise LLMOutputError("LLM 响应缺少 choices[0].message.content") from exc
        if not isinstance(content, str):
            raise LLMOutputError("LLM content 必须是字符串")
        content = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", content.strip(), flags=re.IGNORECASE)
        try:
            value = json.loads(content)
        except json.JSONDecodeError as exc:
            raise LLMOutputError(f"LLM 输出不是合法 JSON：{exc.msg}") from exc
        if not isinstance(value, dict):
            raise LLMOutputError("LLM 输出必须是 JSON 对象")
        if value.get("action") not in {"replace_model", "update_parameters", "add_operation", "remove_operation", "replace_operation", "clarify"}:
            raise LLMOutputError("LLM action 不在允许列表")
        return value
