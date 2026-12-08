from __future__ import annotations

import fnmatch
import os
import re
from pathlib import Path
from typing import List

from ..config import Config
from .base import Tool, ToolError, ToolRegistry

MAX_READ_CHARS = 200_000
MAX_WRITE_CHARS = 2_000_000
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "env", ".mypy_cache", ".pytest_cache", ".idea", ".vscode"}
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz", ".tar", ".7z", ".rar", ".exe", ".dll", ".so", ".dylib", ".pyc", ".woff", ".woff2", ".ttf", ".mp3", ".mp4", ".mov", ".avi", ".bin", ".db", ".sqlite"}


def resolve_path(workspace: Path, path: str, must_exist: bool = False, allow_outside: bool = False) -> Path:
    raw = Path(str(path or ".")).expanduser()
    candidate = raw if raw.is_absolute() else workspace / raw
    resolved = candidate.resolve()
    if not allow_outside:
        try:
            resolved.relative_to(workspace)
        except ValueError:
            raise ToolError(
                f"Akses ditolak: '{path}' berada di luar workspace {workspace}. "
                "Pindahkan file ke dalam workspace atau minta pengguna mengubah workspace."
            )
    if must_exist and not resolved.exists():
        raise ToolError(f"Path tidak ditemukan: {resolved}")
    return resolved


def _is_binary(path: Path) -> bool:
    if path.suffix.lower() in BINARY_SUFFIXES:
        return True
    try:
        with path.open("rb") as handle:
            return b"\x00" in handle.read(2048)
    except OSError:
        return True


def _human_size(size: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{size} B"
        size /= 1024.0
    return f"{size} B"


def read_file(workspace: Path, path: str, start_line: int = 1, end_line: int = 0) -> str:
    target = resolve_path(workspace, path, must_exist=True)
    if target.is_dir():
        raise ToolError(f"'{path}' adalah direktori. Gunakan list_files.")
    if _is_binary(target):
        raise ToolError(f"'{path}' tampaknya file biner dan tidak bisa dibaca sebagai teks.")
    text = target.read_text(encoding="utf-8", errors="replace")
    truncated = len(text) > MAX_READ_CHARS
    if truncated:
        text = text[:MAX_READ_CHARS]
    lines = text.splitlines()
    start = max(1, int(start_line or 1))
    end = int(end_line or 0)
    if end and end >= start:
        lines = lines[start - 1 : end]
        prefix = f"(baris {start}-{end})\n"
    else:
        lines = lines[start - 1 :]
        prefix = f"(baris {start}+)\n" if start > 1 else ""
    body = "\n".join(f"{start + index:>5} | {line}" for index, line in enumerate(lines))
    note = "\n\n[file dipotong karena terlalu besar]" if truncated else ""
    return prefix + body + note


def write_file(workspace: Path, path: str, content: str, append: bool = False) -> str:
    if len(content) > MAX_WRITE_CHARS:
        raise ToolError(f"Konten terlalu besar ({len(content)} karakter, maks {MAX_WRITE_CHARS}).")
    target = resolve_path(workspace, path)
    if target.exists() and target.is_dir():
        raise ToolError(f"'{path}' adalah direktori.")
    target.parent.mkdir(parents=True, exist_ok=True)
    mode = "a" if append else "w"
    with target.open(mode, encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    action = "ditambahkan ke" if append else "ditulis ke"
    return f"Berhasil {action} {target} ({len(content)} karakter, total {target.stat().st_size} byte)."


def list_files(workspace: Path, path: str = ".", recursive: bool = False, max_entries: int = 300) -> str:
    root = resolve_path(workspace, path, must_exist=True)
    if not root.is_dir():
        raise ToolError(f"'{path}' bukan direktori.")
    entries: List[str] = []
    iterator = root.rglob("*") if recursive else root.iterdir()
    for item in iterator:
        if any(part in SKIP_DIRS for part in item.relative_to(root).parts):
            continue
        rel = item.relative_to(root)
        if item.is_dir():
            entries.append(f"{rel}/")
        else:
            try:
                entries.append(f"{rel}  ({_human_size(item.stat().st_size)})")
            except OSError:
                entries.append(str(rel))
        if len(entries) >= max_entries:
            entries.append(f"... (dipotong di {max_entries} entri)")
            break
    if not entries:
        return f"(direktori {root} kosong)"
    return f"Isi {root}:\n" + "\n".join(sorted(entries))


def search_files(workspace: Path, pattern: str, path: str = ".", file_glob: str = "*", max_results: int = 50) -> str:
    root = resolve_path(workspace, path, must_exist=True)
    try:
        regex = re.compile(pattern)
    except re.error as exc:
        raise ToolError(f"Regex tidak valid: {exc}")
    if not root.is_dir():
        raise ToolError(f"'{path}' bukan direktori.")
    results: List[str] = []
    for current, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if not fnmatch.fnmatch(name, file_glob):
                continue
            file_path = Path(current) / name
            try:
                if file_path.stat().st_size > 1_000_000 or _is_binary(file_path):
                    continue
                with file_path.open("r", encoding="utf-8", errors="replace") as handle:
                    for line_number, line in enumerate(handle, 1):
                        if regex.search(line):
                            rel = file_path.relative_to(root)
                            results.append(f"{rel}:{line_number}: {line.rstrip()[:300]}")
                            if len(results) >= max_results:
                                raise StopIteration
            except StopIteration:
                break
            except OSError:
                continue
        if len(results) >= max_results:
            break
    if not results:
        return f"Tidak ada hasil untuk pola '{pattern}' di {root}."
    header = f"Ditemukan {len(results)} hasil untuk '{pattern}' di {root}:"
    return header + "\n" + "\n".join(results)


def delete_path(workspace: Path, path: str, recursive: bool = False) -> str:
    target = resolve_path(workspace, path, must_exist=True)
    if target == workspace:
        raise ToolError("Tidak boleh menghapus workspace itu sendiri.")
    if target.is_dir():
        if not recursive:
            try:
                target.rmdir()
            except OSError:
                raise ToolError(f"Direktori '{path}' tidak kosong. Set recursive=true untuk menghapus semuanya.")
            return f"Direktori kosong {target} dihapus."
        import shutil

        shutil.rmtree(target)
        return f"Direktori {target} beserta isinya dihapus."
    target.unlink()
    return f"File {target} dihapus."


def register(registry: ToolRegistry, config: Config) -> None:
    workspace = config.workspace_path

    registry.register(
        Tool(
            name="read_file",
            description="Baca isi file teks di workspace. Mendukung rentang baris. Nomor baris hanya untuk tampilan, jangan ikut ditulis ulang.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path relatif terhadap workspace."},
                    "start_line": {"type": "integer", "description": "Baris awal (1-based).", "default": 1},
                    "end_line": {"type": "integer", "description": "Baris akhir (inklusif, 0 = sampai akhir).", "default": 0},
                },
                "required": ["path"],
            },
            func=lambda path, start_line=1, end_line=0: read_file(workspace, path, start_line, end_line),
            tags=["file"],
        )
    )
    registry.register(
        Tool(
            name="write_file",
            description="Tulis atau tambahkan teks ke file di workspace. Membuat folder induk bila perlu.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path relatif terhadap workspace."},
                    "content": {"type": "string", "description": "Isi file yang akan ditulis."},
                    "append": {"type": "boolean", "description": "True untuk menambahkan di akhir file.", "default": False},
                },
                "required": ["path", "content"],
            },
            func=lambda path, content, append=False: write_file(workspace, path, content, append),
            tags=["file"],
        )
    )
    registry.register(
        Tool(
            name="list_files",
            description="Daftar file dan folder di workspace, opsional rekursif.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Folder yang ingin dilihat.", "default": "."},
                    "recursive": {"type": "boolean", "description": "Telusuri subfolder.", "default": False},
                    "max_entries": {"type": "integer", "description": "Batas jumlah entri.", "default": 300},
                },
            },
            func=lambda path=".", recursive=False, max_entries=300: list_files(workspace, path, recursive, max_entries),
            tags=["file"],
        )
    )
    registry.register(
        Tool(
            name="search_files",
            description="Cari teks/regex di dalam file workspace (seperti grep).",
            parameters={
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Pola regex yang dicari."},
                    "path": {"type": "string", "description": "Folder awal pencarian.", "default": "."},
                    "file_glob": {"type": "string", "description": "Filter nama file, misal '*.py'.", "default": "*"},
                    "max_results": {"type": "integer", "description": "Batas hasil.", "default": 50},
                },
                "required": ["pattern"],
            },
            func=lambda pattern, path=".", file_glob="*", max_results=50: search_files(workspace, pattern, path, file_glob, max_results),
            tags=["file"],
        )
    )
    registry.register(
        Tool(
            name="delete_path",
            description="Hapus file atau folder di dalam workspace. Memerlukan persetujuan pengguna.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path yang akan dihapus."},
                    "recursive": {"type": "boolean", "description": "Hapus folder beserta isinya.", "default": False},
                },
                "required": ["path"],
            },
            func=lambda path, recursive=False: delete_path(workspace, path, recursive),
            requires_approval=True,
            approval_message=lambda args: f"hapus '{args.get('path')}'" + (" beserta isinya" if args.get("recursive") else ""),
            tags=["file", "destructive"],
        )
    )
