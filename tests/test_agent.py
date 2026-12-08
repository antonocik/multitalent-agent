from __future__ import annotations

from typing import List, Tuple

from multitalent_agent.agent import Agent
from multitalent_agent.console import NullConsole
from multitalent_agent.llm import ToolCall
from multitalent_agent.memory import MemoryStore
from multitalent_agent.prompts import build_system_prompt
from multitalent_agent.talents import build_registry


class FakeClient:
    def __init__(self, responses: List[Tuple[str, List[ToolCall]]]) -> None:
        self.responses = list(responses)
        self.calls: List[list] = []

    def chat(self, messages, tools=None, on_token=None):
        self.calls.append([dict(message) for message in messages])
        content, calls = self.responses.pop(0)
        if on_token and content:
            on_token(content)
        return content, calls


def _agent(config, client, memory, approver=None):
    registry = build_registry(config, memory, approver or (lambda tool, args: True))
    return Agent(config, client, registry, memory, NullConsole())


def test_agent_executes_tool_then_answers(make_config, workspace, tmp_path):
    config = make_config()
    memory = MemoryStore(tmp_path / "memory.json")
    client = FakeClient(
        [
            ("", [ToolCall("call_1", "write_file", {"path": "hasil.txt", "content": "Halo dunia"})]),
            ("Selesai, file sudah dibuat.", []),
        ]
    )
    agent = _agent(config, client, memory)
    answer = agent.run("Buat file hasil.txt")

    assert answer == "Selesai, file sudah dibuat."
    assert (workspace / "hasil.txt").read_text(encoding="utf-8") == "Halo dunia"
    assert len(client.calls) == 2
    second_call = client.calls[1]
    assert second_call[-1]["role"] == "tool"
    assert second_call[-1]["tool_call_id"] == "call_1"
    assert "Berhasil" in second_call[-1]["content"]
    assistant_message = second_call[-2]
    assert assistant_message["tool_calls"][0]["function"]["name"] == "write_file"


def test_agent_reports_denied_tool(make_config, workspace, tmp_path):
    config = make_config()
    memory = MemoryStore(tmp_path / "memory.json")
    client = FakeClient(
        [
            ("", [ToolCall("call_1", "run_shell", {"command": "echo hi > blocked.txt"})]),
            ("Baik, saya tidak menjalankannya.", []),
        ]
    )
    agent = _agent(config, client, memory, approver=lambda tool, args: False)
    answer = agent.run("Jalankan perintah")

    assert answer == "Baik, saya tidak menjalankannya."
    assert not (workspace / "blocked.txt").exists()
    tool_message = client.calls[1][-1]
    assert "DITOLAK" in tool_message["content"]


def test_agent_stops_at_max_steps(make_config, tmp_path):
    config = make_config(max_steps=2)
    memory = MemoryStore(tmp_path / "memory.json")
    client = FakeClient(
        [
            ("", [ToolCall("call_1", "get_datetime", {})]),
            ("", [ToolCall("call_2", "get_datetime", {})]),
        ]
    )
    agent = _agent(config, client, memory)
    answer = agent.run("Berapa waktu sekarang?")

    assert "batas langkah" in answer
    assert len(client.calls) == 2


def test_agent_streams_tokens(make_config, tmp_path):
    config = make_config(stream=True)
    memory = MemoryStore(tmp_path / "memory.json")
    client = FakeClient([("Halo dari model", [])])
    agent = _agent(config, client, memory)
    assert agent.run("Halo") == "Halo dari model"


def test_system_prompt_contains_context(make_config):
    config = make_config(talent="coder")
    prompt = build_system_prompt(config, ["read_file: baca file"], "- catatan lama")
    assert "MTA" in prompt
    assert "Programmer" in prompt
    assert str(config.workspace_path) in prompt
    assert "catatan lama" in prompt


def test_agent_reset_clears_history(make_config, tmp_path):
    config = make_config()
    memory = MemoryStore(tmp_path / "memory.json")
    client = FakeClient([("jawaban", [])])
    agent = _agent(config, client, memory)
    agent.run("halo")
    assert len(agent.messages) > 1
    agent.reset()
    assert agent.messages == []
