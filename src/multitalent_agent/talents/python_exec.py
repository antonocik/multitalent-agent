from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from ..config import Config
from .base import Tool, ToolError, ToolRegistry

MAX_OUTPUT = 20_000
MAX_TIMEOUT = 300


def run_python(workspace: Path, code: str, timeout: int = 60) -> str:
    if not (code or "").strip():
        raise ToolError("Kode Python kosong.")
    timeout = max(1, min(int(timeout or 60), MAX_TIMEOUT))
    try:
        result = subprocess.run(
            [sys.executable, "-E", "-s", "-"],
            input=code,
            cwd=str(workspace),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
    except subprocess.TimeoutExpired:
        raise ToolError(f"Kode Python melebihi batas waktu {timeout} detik dan dihentikan.")
    stdout = result.stdout.rstrip()
    stderr = result.stderr.rstrip()
    parts = [f"exit_code: {result.returncode}"]
    if stdout:
        parts.append("stdout:\n" + stdout[:MAX_OUTPUT])
    if stderr:
        parts.append("stderr:\n" + stderr[:MAX_OUTPUT])
    if not stdout and not stderr:
        parts.append("(tidak ada output; gunakan print() untuk menampilkan hasil)")
    return "\n".join(parts)


def register(registry: ToolRegistry, config: Config) -> None:
    workspace = config.workspace_path

    registry.register(
        Tool(
            name="run_python",
            description=(
                "Jalankan kode Python di workspace dan kembalikan stdout/stderr. "
                "Cocok untuk perhitungan, pengolahan data, dan verifikasi cepat. "
                "Memerlukan persetujuan pengguna."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Kode Python yang akan dieksekusi."},
                    "timeout": {"type": "integer", "description": "Batas waktu detik (maks 300).", "default": 60},
                },
                "required": ["code"],
            },
            func=lambda code, timeout=60: run_python(workspace, code, timeout),
            requires_approval=True,
            approval_message=lambda args: "jalankan kode Python (" + str(len(args.get("code", ""))) + " karakter)",
            tags=["system"],
        )
    )
