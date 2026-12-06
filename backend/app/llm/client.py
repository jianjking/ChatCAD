from __future__ import annotations

import json
import os
from typing import Any, Dict

import httpx


class LLMClient:
    """Small optional adapter. It is unused in local-demo mode unless configured."""

    def __init__(self) -> None:
        self.base_url = os.getenv("LLM_BASE_URL", "").rstrip("/")
        self.api_key = os.getenv("LLM_API_KEY", "")
        self.model = os.getenv("LLM_MODEL", "")

    @property
    def enabled(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)

    def structured_instruction(self, user_message: str, context: Dict[str, Any]) -> Dict[str, Any]:
        if not self.enabled:
            raise RuntimeError("LLM 未配置，当前使用 local-demo 模式")
        payload = {
            "model": self.model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": "你是参数化 CAD 助手，只返回 JSON 建模指令，不执行代码。"},
                {"role": "user", "content": json.dumps({"message": user_message, "context": context}, ensure_ascii=False)},
            ],
            "response_format": {"type": "json_object"},
        }
        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json=payload,
            timeout=30,
            trust_env=False,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        value = json.loads(content)
        if not isinstance(value, dict):
            raise ValueError("LLM 输出必须是 JSON 对象")
        return value
