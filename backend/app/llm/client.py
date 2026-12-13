from __future__ import annotations

import json
import logging
import os
import re
from typing import Any
from uuid import uuid4

import httpx
from pydantic import ValidationError

from app.llm.prompt import CAD_SYSTEM_PROMPT, build_user_prompt
from app.llm.protocol import INSTRUCTION, INSTRUCTION_SCHEMA
from app.schemas import ModelDocument
from app.services.commands import ModelCommandError, apply_instruction
from app.services.secure_store import CredentialStoreError
from app.services.settings import DOUBAO_BASE_URL, resolve_runtime_settings


class LLMConfigurationError(RuntimeError):
    pass


class LLMRequestError(RuntimeError):
    def __init__(self, message: str, *, retryable: bool = True, format_rejected: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.format_rejected = format_rejected


class LLMOutputError(RuntimeError):
    pass


logger = logging.getLogger("uvicorn.error.chatcad.llm")


class LLMClient:
    """OpenAI-compatible JSON planner with explicit mode selection and retries."""

    def __init__(self) -> None:
        self.mode = os.getenv("LLM_MODE", "auto").strip().lower()
        self.base_url = os.getenv("LLM_BASE_URL", "").rstrip("/")
        self.api_key = os.getenv("LLM_API_KEY", "")
        self.model = os.getenv("LLM_MODEL", "")
        self.timeout = float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))
        self.max_retries = max(0, min(3, int(os.getenv("LLM_MAX_RETRIES", "2"))))
        self.last_usage: dict[str, Any] | None = None
        self.request_meta: dict[str, Any] = {}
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

    def structured_instruction(self, user_message: str, model: dict[str, Any] | None, conversation: list[dict[str, str]]) -> dict[str, Any]:
        if self.effective_mode != "llm":
            raise LLMConfigurationError("当前不是真实 LLM 模式")
        current = ModelDocument.model_validate(model or {})
        user_prompt = build_user_prompt(user_message, model, conversation)
        previous_error = ""
        response_format = "json_schema"
        chat_id = uuid4().hex
        for attempt in range(1, self.max_retries + 2):
            try:
                value = self._request_once(user_prompt, previous_error, response_format, chat_id, attempt)
                # Use the same command checks as /api/chat before spending the retry budget.
                if value["action"] != "clarify":
                    apply_instruction(current, value)
            except LLMRequestError as exc:
                if (not exc.retryable and not exc.format_rejected) or attempt > self.max_retries:
                    raise
                if exc.format_rejected:
                    response_format = "json_object" if self.base_url == DOUBAO_BASE_URL else "text"
            except (LLMOutputError, ModelCommandError, ValidationError) as exc:
                logger.info("ChatCAD LLM plan rejected chat_id=%s attempt=%d", chat_id, attempt)
                previous_error = str(exc)[:200] if not isinstance(exc, ValidationError) else "操作参数未通过验证"
                if attempt > self.max_retries:
                    raise LLMOutputError(f"模型输出未通过校验：{previous_error}") from None
            else:
                self.request_meta["action"] = value["action"]
                logger.info("ChatCAD LLM plan accepted chat_id=%s attempt=%d action=%s", chat_id, attempt, value["action"])
                return value
        raise LLMOutputError("LLM 未返回有效指令")

    def _request_once(self, user_prompt: str, previous_error: str, response_format: str, chat_id: str, attempt: int) -> dict[str, Any]:
        is_ark = self.base_url == DOUBAO_BASE_URL
        messages = [
            {"role": "system", "content": CAD_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]
        if previous_error:
            messages.append({"role": "user", "content": f"上次输出未通过校验：{previous_error}。请根据 current_model 和 output_schema 返回修正后的 JSON。"})
        payload: dict[str, Any] = {"model": self.model, "temperature": 0, "messages": messages}
        if is_ark:
            payload["thinking"] = {"type": "disabled"}
        if response_format == "json_schema":
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "chatcad_instruction", "strict": True, "schema": INSTRUCTION_SCHEMA},
            }
        elif response_format == "json_object":
            payload["response_format"] = {"type": "json_object"}

        provider = "volcengine-ark" if is_ark else "openai-compatible"
        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json=payload,
                timeout=self.timeout,
                trust_env=False,
            )
        except httpx.TimeoutException:
            logger.info("ChatCAD LLM timeout chat_id=%s attempt=%d provider=%s", chat_id, attempt, provider)
            raise LLMRequestError("LLM 请求超时") from None
        except httpx.RequestError:
            logger.info("ChatCAD LLM network error chat_id=%s attempt=%d provider=%s", chat_id, attempt, provider)
            raise LLMRequestError("LLM 网络请求失败") from None

        status = response.status_code
        upstream_id = response.headers.get("x-request-id", "")
        if not is_ark or self.api_key in upstream_id or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", upstream_id):
            upstream_id = ""
        self.request_meta = {
            "chat_id": chat_id,
            "provider": provider,
            "model": self.model if is_ark and self.api_key not in self.model else None,
            "source": self.runtime_source,
            "attempt": attempt,
            "response_format": response_format,
            "status": status,
            "upstream_request_id": upstream_id or None,
        }
        logger.info(
            "ChatCAD LLM response chat_id=%s attempt=%d provider=%s model=%s source=%s format=%s status=%d upstream_request_id=%s",
            chat_id, attempt, provider, self.request_meta["model"], self.runtime_source, response_format, status, upstream_id or "-",
        )

        if not response.is_success:
            if status in {401, 403}:
                raise LLMRequestError("LLM 鉴权失败，请检查模型设置中的 API Key", retryable=False)
            if status == 429:
                raise LLMRequestError("LLM 请求被限流，请稍后重试", retryable=False)
            format_rejected = status == 400 and response_format == "json_schema" and (
                not is_ark or "response_format" in response.text or "json_schema" in response.text
            )
            raise LLMRequestError(f"LLM 服务返回 HTTP {status}", retryable=status >= 500, format_rejected=format_rejected)

        try:
            response_payload = response.json()
            usage = response_payload.get("usage")
            self.last_usage = usage if isinstance(usage, dict) else None
            content = response_payload["choices"][0]["message"]["content"]
        except (AttributeError, KeyError, IndexError, TypeError, ValueError):
            raise LLMOutputError("LLM 响应缺少 choices[0].message.content") from None
        if not isinstance(content, str):
            raise LLMOutputError("LLM content 必须是字符串")
        content = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", content.strip(), flags=re.IGNORECASE)
        try:
            value = json.loads(content)
        except ValueError:
            raise LLMOutputError("LLM 输出不是合法 JSON") from None
        try:
            return INSTRUCTION.validate_python(value).model_dump()
        except ValidationError as exc:
            error = exc.errors(include_input=False, include_context=False, include_url=False)[0]
            if error["type"] in {"union_tag_not_found", "union_tag_invalid"}:
                raise LLMOutputError("LLM 缺少有效的 action") from None
            if error["type"] == "extra_forbidden":
                raise LLMOutputError("LLM 返回了协议未声明的字段") from None
            field = ".".join(str(part) for part in error["loc"])
            raise LLMOutputError(f"LLM 字段缺失或类型无效：{field}") from None
