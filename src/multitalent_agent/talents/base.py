from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


class ToolError(RuntimeError):
    """Kesalahan tool yang aman ditampilkan ke model."""


Approver = Callable[["Tool", Dict[str, Any]], bool]


@dataclass
class Tool:
    name: str
    description: str
    parameters: Dict[str, Any]
    func: Callable[..., str]
    requires_approval: bool = False
    approval_message: Optional[Callable[[Dict[str, Any]], str]] = None
    tags: List[str] = field(default_factory=list)

    def schema(self) -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def describe_call(self, args: Dict[str, Any]) -> str:
        if self.approval_message:
            try:
                return self.approval_message(args)
            except Exception:
                pass
        preview = json.dumps(args, ensure_ascii=False)
        if len(preview) > 300:
            preview = preview[:300] + "..."
        return preview


class ToolRegistry:
    def __init__(self, approver: Optional[Approver] = None) -> None:
        self._tools: Dict[str, Tool] = {}
        self.approver: Approver = approver or (lambda tool, args: not tool.requires_approval)

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Tool '{tool.name}' sudah terdaftar.")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Optional[Tool]:
        return self._tools.get(name)

    def names(self) -> List[str]:
        return list(self._tools)

    def tools(self) -> List[Tool]:
        return list(self._tools.values())

    def schemas(self) -> List[Dict[str, Any]]:
        return [tool.schema() for tool in self._tools.values()]

    def summaries(self) -> List[str]:
        return [f"{tool.name}: {tool.description.splitlines()[0]}" for tool in self._tools.values()]

    def execute(self, name: str, args: Dict[str, Any]) -> str:
        tool = self.get(name)
        if tool is None:
            return f"ERROR: tool '{name}' tidak dikenal. Tool tersedia: {', '.join(self.names())}."
        if tool.requires_approval and not self.approver(tool, args):
            return (
                "DITOLAK: pengguna tidak mengizinkan eksekusi tool ini. "
                "Jangan mencoba lagi tanpa izin; tanyakan kepada pengguna."
            )
        try:
            result = tool.func(**args)
        except TypeError as exc:
            return f"ERROR: argumen tidak valid untuk {name}: {exc}"
        except ToolError as exc:
            return f"ERROR: {exc}"
        except Exception as exc:  # tool failures must not crash the agent loop
            return f"ERROR: {type(exc).__name__}: {exc}"
        if result is None:
            return "(selesai tanpa output)"
        return str(result)
