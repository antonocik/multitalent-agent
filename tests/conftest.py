from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from multitalent_agent.config import Config  # noqa: E402


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    path = tmp_path / "workspace"
    path.mkdir()
    return path


@pytest.fixture
def make_config(workspace: Path):
    def _make(**overrides) -> Config:
        data = {
            "provider": "ollama",
            "model": "test-model",
            "base_url": "http://127.0.0.1:9/v1",
            "workspace": str(workspace),
            "api_key": "",
            "stream": False,
            "auto_approve": True,
        }
        data.update(overrides)
        return Config(**data)

    return _make
