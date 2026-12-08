from __future__ import annotations

from datetime import datetime, timezone

from .base import Tool, ToolError, ToolRegistry


def get_datetime(timezone_name: str = "") -> str:
    local = datetime.now().astimezone()
    lines = [
        f"Waktu lokal: {local.strftime('%Y-%m-%d %H:%M:%S %Z')} (UTC{local.strftime('%z')})",
        f"UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}",
        f"Unix timestamp: {int(local.timestamp())}",
    ]
    if timezone_name:
        try:
            from zoneinfo import ZoneInfo

            target = datetime.now(ZoneInfo(timezone_name))
            lines.append(f"{timezone_name}: {target.strftime('%Y-%m-%d %H:%M:%S %Z')}")
        except Exception as exc:
            raise ToolError(f"Timezone '{timezone_name}' tidak dikenal: {exc}")
    return "\n".join(lines)


def register(registry: ToolRegistry) -> None:
    registry.register(
        Tool(
            name="get_datetime",
            description="Ambil tanggal dan waktu saat ini (lokal, UTC, dan timezone tertentu).",
            parameters={
                "type": "object",
                "properties": {
                    "timezone": {"type": "string", "description": "Nama timezone IANA, misal 'Asia/Jakarta'.", "default": ""},
                },
            },
            func=lambda timezone="": get_datetime(timezone),
            tags=["utility"],
        )
    )
