from __future__ import annotations

import os

import pytest

from multitalent_agent.config import Config, load_config, set_provider

ENV_KEYS = [
    "MTA_PROVIDER",
    "MTA_MODEL",
    "MTA_BASE_URL",
    "MTA_API_KEY",
    "MTA_WORKSPACE",
    "MTA_TALENT",
    "MTA_TEMPERATURE",
    "MTA_MAX_STEPS",
    "MTA_STREAM",
    "MTA_VERBOSE",
    "MTA_AUTO_APPROVE",
    "MTA_ALLOW_LOCAL_FETCH",
    "OPENAI_API_KEY",
    "TAVILY_API_KEY",
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def test_presets_fill_defaults():
    config = Config(provider="gemini")
    assert config.base_url.endswith("/openai")
    assert config.model == "gemini-2.0-flash"


def test_set_provider_resets_endpoint_and_clears_key():
    config = Config(provider="openai", api_key="secret")
    set_provider(config, "ollama")
    assert config.base_url == "http://localhost:11434/v1"
    assert config.model == "llama3.1"
    assert config.api_key == ""


def test_validate_requires_key_for_openai():
    config = Config(provider="openai")
    assert "API key" in (config.validate() or "")


def test_validate_allows_local_provider_without_key():
    config = Config(provider="ollama")
    assert config.validate() is None


def test_validate_allows_keyless_custom_endpoint():
    config = Config(provider="custom", base_url="http://127.0.0.1:8000/v1", model="local")
    assert config.validate() is None


def test_env_overrides_file(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    Config(provider="openai", model="gpt-4o", workspace=str(tmp_path)).save(path)
    monkeypatch.setenv("MTA_MODEL", "gpt-4.1-mini")
    config = load_config(path)
    assert config.model == "gpt-4.1-mini"
    assert config.provider == "openai"


def test_env_provider_switch_resets_stale_endpoint(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    Config(provider="openai", model="gpt-4o", base_url="https://api.openai.com/v1", workspace=str(tmp_path)).save(path)
    monkeypatch.setenv("MTA_PROVIDER", "ollama")
    config = load_config(path)
    assert config.provider == "ollama"
    assert config.base_url == "http://localhost:11434/v1"
    assert config.model == "llama3.1"
    assert config.api_key == ""


def test_save_load_roundtrip(tmp_path):
    path = tmp_path / "nested" / "config.json"
    config = Config(
        provider="groq",
        model="llama-3.3-70b-versatile",
        workspace=str(tmp_path / "ws"),
        talent="coder",
        temperature=0.7,
        max_steps=5,
    )
    config.save(path)
    loaded = load_config(path)
    assert loaded.provider == "groq"
    assert loaded.talent == "coder"
    assert loaded.temperature == 0.7
    assert loaded.max_steps == 5


@pytest.mark.skipif(os.name == "nt", reason="permission bits berbeda di Windows")
def test_config_file_is_private(tmp_path):
    path = tmp_path / "config.json"
    Config(provider="ollama", workspace=str(tmp_path)).save(path)
    assert oct(path.stat().st_mode & 0o777) == "0o600"


def test_workspace_expands_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    config = Config(provider="ollama", workspace="~/agent-ws")
    assert str(config.workspace_path) == str((tmp_path / "agent-ws").resolve())
