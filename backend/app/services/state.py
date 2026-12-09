from __future__ import annotations

import json
import threading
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
        self.lock = threading.RLock()
        self.version = 0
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
        self.version = 1

    def _persist(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(self.current.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")

    def commit(self, model: ModelDocument) -> None:
        with self.lock:
            self.current = model
            self.history = self.history[: self.index + 1] + [model]
            self.index = len(self.history) - 1
            self.version += 1
            self._persist()

    def undo(self) -> ModelDocument:
        with self.lock:
            if self.index > 0:
                self.index -= 1
                self.current = self.history[self.index]
                self.version += 1
                self._persist()
            return self.current

    def redo(self) -> ModelDocument:
        with self.lock:
            if self.index < len(self.history) - 1:
                self.index += 1
                self.current = self.history[self.index]
                self.version += 1
                self._persist()
            return self.current

    def record_message(self, role: str, content: str) -> None:
        with self.lock:
            self.conversation.append({"role": role, "content": content})
            self.conversation = self.conversation[-12:]
