from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import List, Tuple

from ..config import Config
from .base import Tool, ToolError, ToolRegistry

MAX_OUTPUT = 20_000
MAX_TIMEOUT = 300

DENY_PATTERNS: List[Tuple[str, str]] = [
    (r"(?i)\brm\s+(-[a-zA-Z]*[rf][a-zA-Z]*\s+)+(/|~|\$HOME)(\s|$|\*)", "menghapus seluruh sistem/home"),
    (r"(?i)\brm\s+.*--no-preserve-root", "menghapus root tanpa pengaman"),
    (r"(?i)\bfind\s+/\s+.*-delete", "menghapus file dari root"),
    (r"(?i)\bmkfs(\.|\s)", "memformat partisi"),
    (r"(?i)\bdd\b.*\bof=/dev/(sd|nvme|hd|disk)", "menulis langsung ke disk"),
    (r"(?i):\(\)\s*\{.*\}\s*;\s*:", "fork bomb"),
    (r"(?i)\b(shutdown|reboot|poweroff|halt)\b", "mematikan komputer"),
    (r"(?i)\bformat\s+[a-zA-Z]:", "memformat drive Windows"),
    (r"(?i)\bdel\s+/[sfq].*[a-zA-Z]:\\", "menghapus drive Windows"),
    (r"(?i)\bremove-item\b.*-recurse.*[a-zA-Z]:\\", "menghapus drive Windows"),
    (r"(?i)(curl|wget)\b[^|]*\|\s*(sudo\s+)?(ba|z|k)?sh\b", "menjalankan script dari internet (pipe to shell)"),
    (r"(?i)\bchmod\s+-R\s+777\s+/", "mengubah permission seluruh sistem"),
    (r"(?i)\bchown\s+-R\s+.*\s+/(\s|$)", "mengubah owner seluruh sistem"),
]


def check_command(command: str) -> None:
    for pattern, reason in DENY_PATTERNS:
        if re.search(pattern, command):
            raise ToolError(
                f"Perintah diblokir oleh pengaman MTA ({reason}). "
                "Jika ini benar-benar diperlukan, jalankan manual di terminal."
            )


def _truncate(text: str) -> str:
    if len(text) <= MAX_OUTPUT:
        return text
    return text[:MAX_OUTPUT] + f"\n... [output dipotong, total {len(text)} karakter]"


def run_shell(workspace: Path, command: str, timeout: int = 60) -> str:
    command = (command or "").strip()
    if not command:
        raise ToolError("Perintah kosong.")
    check_command(command)
    timeout = max(1, min(int(timeout or 60), MAX_TIMEOUT))
    try:
        result = subprocess.run(
            command,
            shell=True,
            cwd=str(workspace),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
    except subprocess.TimeoutExpired:
        raise ToolError(f"Perintah melebihi batas waktu {timeout} detik dan dihentikan.")
    parts = [f"exit_code: {result.returncode}"]
    if result.stdout.strip():
        parts.append("stdout:\n" + _truncate(result.stdout.rstrip()))
    if result.stderr.strip():
        parts.append("stderr:\n" + _truncate(result.stderr.rstrip()))
    if not result.stdout.strip() and not result.stderr.strip():
        parts.append("(tidak ada output)")
    return "\n".join(parts)


def register(registry: ToolRegistry, config: Config) -> None:
    workspace = config.workspace_path

    def _func(command: str, timeout: int = 60) -> str:
        return run_shell(workspace, command, timeout)

    registry.register(
        Tool(
            name="run_shell",
            description=(
                "Jalankan perintah terminal di workspace (bash/sh di Linux/macOS, cmd di Windows). "
                "Gunakan untuk instalasi paket, git, menjalankan program, dan verifikasi. "
                "Memerlukan persetujuan pengguna."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Perintah shell yang akan dijalankan."},
                    "timeout": {"type": "integer", "description": "Batas waktu detik (maks 300).", "default": 60},
                },
                "required": ["command"],
            },
            func=_func,
            requires_approval=True,
            approval_message=lambda args: f"jalankan perintah: {args.get('command')}",
            tags=["system", "destructive"],
        )
    )
