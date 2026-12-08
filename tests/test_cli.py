from __future__ import annotations

import pytest

from multitalent_agent import cli, commands, config as config_module, repl
from multitalent_agent.config import load_config
from multitalent_agent.console import Console
from multitalent_agent.memory import MemoryStore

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
def isolated(tmp_path, monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    path = tmp_path / "config.json"
    monkeypatch.setattr(config_module, "CONFIG_PATH", path)
    monkeypatch.setattr(commands, "CONFIG_PATH", path)
    monkeypatch.setattr(repl, "CONFIG_PATH", path)
    return path


def test_parser_defaults():
    args = cli._build_parser().parse_args(["--talent", "coder", "halo", "dunia"])
    assert args.talent == "coder"
    assert args.prompt == ["halo", "dunia"]


def test_main_requires_setup_without_key(isolated):
    assert cli.main(["halo"]) == 2


def test_main_config_command(isolated, capsys):
    assert cli.main(["config"]) == 0
    output = capsys.readouterr().out
    assert "Konfigurasi MTA" in output


def test_main_talents_command(capsys):
    assert cli.main(["talents"]) == 0
    output = capsys.readouterr().out
    assert "Programmer" in output
    assert "run_python" in output


def test_setup_wizard_ollama(isolated, monkeypatch, capsys):
    answers = iter(["7", "", "", ""])
    monkeypatch.setattr("builtins.input", lambda *args: next(answers))
    assert commands.cmd_setup() == 0
    saved = load_config(isolated)
    assert saved.provider == "ollama"
    assert saved.base_url == "http://localhost:11434/v1"
    assert saved.model == "llama3.1"


def test_session_commands(tmp_path, make_config, monkeypatch):
    monkeypatch.setattr(repl, "MemoryStore", lambda: MemoryStore(tmp_path / "memory.json"))
    session = repl.Session(make_config(), Console(color=False))
    try:
        assert session.handle_command("/talent coder") is True
        assert session.config.talent == "coder"
        session.handle_command("/model baru")
        assert session.config.model == "baru"
        session.handle_command("/yes")
        assert session.approval.auto is True
        session.handle_command("/no")
        assert session.approval.auto is False
        session.handle_command("/stream")
        assert session.config.stream is True
        session.handle_command("/remember fakta penting")
        assert session.memory.count() == 1
        session.handle_command("/memory fakta")
        session.handle_command("/tools")
        session.handle_command("/config")
        session.handle_command("/clear")
        assert session.agent.messages == []
        assert session.handle_command("/tidak-dikenal") is True
        assert session.handle_command("/exit") is False
    finally:
        session.close()
