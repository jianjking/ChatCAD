from __future__ import annotations

import json
from pathlib import Path

from app.schemas import ModelDocument


class ModelStateStore:
    """Transactional model history shared by API and tests."""

    def __init__(self, state_path: Path, initial: ModelDocument) -> None:
        self.state_path = state_path
        self.current = initial
        self.history = [initial]
        self.index = 0
        self.conversation: list[dict[str, str]] = []
        self._load()

    def _load(self) -> None:
        if not self.state_path.exists():
            return
        try:
            loaded = ModelDocument.model_validate(json.loads(self.state_path.read_text(encoding="utf-8")))
        except (OSError, ValueError, json.JSONDecodeError):
            return
        self.current = loaded
        self.history = [loaded]
        self.index = 0

    def commit(self, model: ModelDocument) -> None:
        self.current = model
        self.history = self.history[: self.index + 1] + [model]
        self.index = len(self.history) - 1
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(model.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")

    def undo(self) -> ModelDocument:
        if self.index > 0:
            self.index -= 1
            self.current = self.history[self.index]
        return self.current

    def redo(self) -> ModelDocument:
        if self.index < len(self.history) - 1:
            self.index += 1
            self.current = self.history[self.index]
        return self.current

    def record_message(self, role: str, content: str) -> None:
        self.conversation.append({"role": role, "content": content})
        self.conversation = self.conversation[-12:]
