from __future__ import annotations

from typing import Optional

from ..config import Config
from ..memory import MemoryStore
from . import datetime_tool, files, memory_tool, python_exec, shell, web
from .base import Approver, ToolRegistry


def build_registry(config: Config, memory: MemoryStore, approver: Optional[Approver] = None) -> ToolRegistry:
    registry = ToolRegistry(approver)
    files.register(registry, config)
    shell.register(registry, config)
    python_exec.register(registry, config)
    web.register(registry, config)
    memory_tool.register(registry, memory)
    datetime_tool.register(registry)
    return registry


__all__ = ["build_registry", "ToolRegistry"]
