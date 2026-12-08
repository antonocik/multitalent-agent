from __future__ import annotations

from ..memory import MemoryStore
from .base import Tool, ToolRegistry


def register(registry: ToolRegistry, memory: MemoryStore) -> None:
    def remember(content: str, tags: str = "") -> str:
        item = memory.add(content, tags)
        return f"Tersimpan di memori (id={item['id']}, {item['time']})."

    def recall(query: str = "", limit: int = 10) -> str:
        limit = max(1, min(int(limit or 10), 50))
        items = memory.search(query, limit) if query.strip() else memory.recent(limit)
        return memory.format_items(items)

    registry.register(
        Tool(
            name="remember",
            description="Simpan catatan penting ke memori jangka panjang yang bertahan antar sesi.",
            parameters={
                "type": "object",
                "properties": {
                    "content": {"type": "string", "description": "Informasi yang ingin diingat."},
                    "tags": {"type": "string", "description": "Tag dipisah koma (opsional).", "default": ""},
                },
                "required": ["content"],
            },
            func=remember,
            tags=["memory"],
        )
    )
    registry.register(
        Tool(
            name="recall",
            description="Cari catatan di memori jangka panjang. Tanpa query, kembalikan catatan terbaru.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Kata kunci pencarian.", "default": ""},
                    "limit": {"type": "integer", "description": "Jumlah catatan maksimum.", "default": 10},
                },
            },
            func=recall,
            tags=["memory"],
        )
    )
