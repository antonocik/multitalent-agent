from __future__ import annotations

import os
import sys
from typing import TextIO

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
MAGENTA = "\033[35m"
CYAN = "\033[36m"


class Console:
    def __init__(self, stream: TextIO = None, color: bool = None) -> None:
        self.stream = stream or sys.stdout
        if color is None:
            color = (
                hasattr(self.stream, "isatty")
                and self.stream.isatty()
                and os.environ.get("NO_COLOR") is None
                and os.environ.get("TERM") != "dumb"
            )
        self.color = color
        if os.name == "nt":
            try:
                os.system("")
            except Exception:
                pass

    def _paint(self, code: str, text: str) -> str:
        return f"{code}{text}{RESET}" if self.color else text

    def _write(self, text: str) -> None:
        self.stream.write(text)
        self.stream.flush()

    def print(self, text: str = "") -> None:
        self._write(text + "\n")

    def info(self, text: str) -> None:
        self._write(self._paint(CYAN, text) + "\n")

    def success(self, text: str) -> None:
        self._write(self._paint(GREEN, text) + "\n")

    def warn(self, text: str) -> None:
        self._write(self._paint(YELLOW, text) + "\n")

    def error(self, text: str) -> None:
        self._write(self._paint(RED, text) + "\n")

    def dim(self, text: str) -> None:
        self._write(self._paint(DIM, text) + "\n")

    def bold(self, text: str) -> None:
        self._write(self._paint(BOLD, text) + "\n")

    def tool_call(self, name: str, args: str) -> None:
        self._write(self._paint(MAGENTA, f"  ⚙ {name}") + self._paint(DIM, f"({args})") + "\n")

    def tool_result(self, text: str, max_lines: int = 6) -> None:
        lines = text.splitlines()
        shown = lines[:max_lines]
        for line in shown:
            self._write(self._paint(DIM, "    " + line) + "\n")
        if len(lines) > max_lines:
            self._write(self._paint(DIM, f"    ... (+{len(lines) - max_lines} baris)") + "\n")

    def token(self, text: str) -> None:
        self._write(text)

    def stream_end(self) -> None:
        self._write("\n")


class NullConsole(Console):
    def __init__(self) -> None:
        super().__init__(stream=open(os.devnull, "w", encoding="utf-8"), color=False)

    def _write(self, text: str) -> None:
        pass
