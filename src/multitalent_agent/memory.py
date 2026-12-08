from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import APP_DIR


class MemoryStore:
    def __init__(self, path: Optional[Path] = None, limit: int = 500) -> None:
        self.path = Path(path) if path else APP_DIR / "memory.json"
        self.limit = limit
        self._items: List[Dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self._items = [item for item in data if isinstance(item, dict) and item.get("content")]
        except (OSError, json.JSONDecodeError):
            self._items = []

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._items = self._items[-self.limit :]
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), prefix=".memory-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(self._items, handle, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def add(self, content: str, tags: str = "") -> Dict[str, Any]:
        content = (content or "").strip()
        if not content:
            raise ValueError("Catatan tidak boleh kosong.")
        item = {
            "id": len(self._items) + 1,
            "time": datetime.now().isoformat(timespec="seconds"),
            "content": content[:4000],
            "tags": [tag.strip() for tag in tags.split(",") if tag.strip()],
        }
        self._items.append(item)
        self._save()
        return item

    def search(self, query: str = "", limit: int = 10) -> List[Dict[str, Any]]:
        terms = [term for term in (query or "").lower().split() if term]
        scored = []
        for item in self._items:
            haystack = (item["content"] + " " + " ".join(item.get("tags", []))).lower()
            score = sum(haystack.count(term) for term in terms) if terms else 0
            if terms and score == 0:
                continue
            scored.append((score, item))
        if terms:
            scored.sort(key=lambda pair: (pair[0], pair[1]["time"]), reverse=True)
        return [item for _, item in scored[-limit:][::-1]]

    def recent(self, limit: int = 15) -> List[Dict[str, Any]]:
        return self._items[-limit:]

    def clear(self) -> int:
        count = len(self._items)
        self._items = []
        self._save()
        return count

    def count(self) -> int:
        return len(self._items)

    def format_items(self, items: List[Dict[str, Any]]) -> str:
        if not items:
            return "(kosong)"
        lines = []
        for item in items:
            tags = f" [{', '.join(item['tags'])}]" if item.get("tags") else ""
            lines.append(f"- ({item['time']}) {item['content']}{tags}")
        return "\n".join(lines)
