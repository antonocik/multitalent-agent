from __future__ import annotations

import pytest

from multitalent_agent.talents.base import ToolError, ToolRegistry
from multitalent_agent.talents import files


def test_write_and_read_roundtrip(workspace):
    files.write_file(workspace, "notes/halo.txt", "Halo dunia\nbaris dua")
    content = files.read_file(workspace, "notes/halo.txt")
    assert "Halo dunia" in content
    assert "baris dua" in content
    assert "    1 | Halo dunia" in content


def test_read_line_range(workspace):
    files.write_file(workspace, "f.txt", "a\nb\nc\nd")
    content = files.read_file(workspace, "f.txt", start_line=2, end_line=3)
    assert "    2 | b" in content
    assert "    3 | c" in content
    assert "    1 | a" not in content
    assert "    4 | d" not in content


def test_append(workspace):
    files.write_file(workspace, "f.txt", "satu\n")
    files.write_file(workspace, "f.txt", "dua\n", append=True)
    assert (workspace / "f.txt").read_text(encoding="utf-8") == "satu\ndua\n"


def test_list_files_recursive(workspace):
    files.write_file(workspace, "a.txt", "x")
    files.write_file(workspace, "sub/b.txt", "y")
    listing = files.list_files(workspace, ".", recursive=True)
    assert "a.txt" in listing
    assert "sub" in listing
    assert "b.txt" in listing


def test_search_files(workspace):
    files.write_file(workspace, "src/app.py", "def halo():\n    return 'dunia'\n")
    result = files.search_files(workspace, r"def \w+", path=".", file_glob="*.py")
    assert "src/app.py:1" in result
    assert "halo" in result


def test_sandbox_blocks_parent_escape(workspace):
    with pytest.raises(ToolError):
        files.read_file(workspace, "../rahasia.txt")
    with pytest.raises(ToolError):
        files.write_file(workspace, "../keluar.txt", "x")


def test_sandbox_blocks_absolute_path(workspace, tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("rahasia", encoding="utf-8")
    with pytest.raises(ToolError):
        files.read_file(workspace, str(outside))


def test_sandbox_blocks_symlink_escape(workspace, tmp_path):
    outside = tmp_path / "secret.txt"
    outside.write_text("rahasia", encoding="utf-8")
    link = workspace / "link.txt"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlink tidak didukung")
    with pytest.raises(ToolError):
        files.read_file(workspace, "link.txt")


def test_binary_file_rejected(workspace):
    (workspace / "data.bin").write_bytes(b"\x00\x01\x02")
    with pytest.raises(ToolError):
        files.read_file(workspace, "data.bin")


def test_delete_requires_approval(workspace, make_config):
    target = workspace / "hapus.txt"
    target.write_text("x", encoding="utf-8")
    registry = ToolRegistry(lambda tool, args: False)
    files.register(registry, make_config())
    result = registry.execute("delete_path", {"path": "hapus.txt"})
    assert "DITOLAK" in result
    assert target.exists()


def test_delete_with_approval(workspace, make_config):
    target = workspace / "hapus.txt"
    target.write_text("x", encoding="utf-8")
    registry = ToolRegistry(lambda tool, args: True)
    files.register(registry, make_config())
    result = registry.execute("delete_path", {"path": "hapus.txt"})
    assert "dihapus" in result
    assert not target.exists()


def test_registry_rejects_unknown_tool_and_bad_args(workspace, make_config):
    registry = ToolRegistry()
    files.register(registry, make_config())
    assert "tidak dikenal" in registry.execute("tidak_ada", {})
    result = registry.execute("read_file", {"tidak_valid": 1})
    assert result.startswith("ERROR: argumen tidak valid")
