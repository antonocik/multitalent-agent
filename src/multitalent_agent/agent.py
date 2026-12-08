from __future__ import annotations

import json
from typing import Any, Dict, List

from .config import Config
from .console import Console
from .llm import LLMClient, ToolCall
from .memory import MemoryStore
from .prompts import build_system_prompt
from .talents.base import ToolRegistry

MAX_MESSAGES = 60
KEEP_MESSAGES = 40


class Agent:
    def __init__(
        self,
        config: Config,
        client: LLMClient,
        registry: ToolRegistry,
        memory: MemoryStore,
        console: Console,
    ) -> None:
        self.config = config
        self.client = client
        self.registry = registry
        self.memory = memory
        self.console = console
        self.messages: List[Dict[str, Any]] = []
        self._system_message()

    def _system_message(self) -> Dict[str, Any]:
        memory_text = self.memory.format_items(self.memory.recent(15))
        content = build_system_prompt(self.config, self.registry.summaries(), memory_text)
        return {"role": "system", "content": content}

    def reset(self) -> None:
        self.messages = []

    def _trim(self) -> None:
        if len(self.messages) <= MAX_MESSAGES:
            return
        system = self.messages[0]
        rest = self.messages[1:]
        cut = len(rest) - KEEP_MESSAGES
        while cut < len(rest) and rest[cut].get("role") == "tool":
            cut += 1
        self.messages = [system] + rest[cut:]

    def _preview(self, call: ToolCall) -> str:
        text = json.dumps(call.arguments, ensure_ascii=False)
        return text if len(text) <= 200 else text[:200] + "..."

    def run(self, user_input: str) -> str:
        if not self.messages:
            self.messages = [self._system_message()]
        else:
            self.messages[0] = self._system_message()
        self.messages.append({"role": "user", "content": user_input})

        emitted = False

        def on_token(text: str) -> None:
            nonlocal emitted
            emitted = True
            self.console.token(text)

        for _ in range(max(1, self.config.max_steps)):
            content, calls = self.client.chat(
                self.messages,
                tools=self.registry.schemas(),
                on_token=on_token if self.config.stream else None,
            )
            if content and not self.config.stream:
                self.console.print(content)
            if emitted:
                self.console.stream_end()
                emitted = False
            if not calls:
                self.messages.append({"role": "assistant", "content": content})
                self._trim()
                return content

            self.messages.append(
                {
                    "role": "assistant",
                    "content": content or None,
                    "tool_calls": [call.as_message() for call in calls],
                }
            )
            for call in calls:
                self.console.tool_call(call.name, self._preview(call))
                result = self.registry.execute(call.name, call.arguments)
                self.console.tool_result(result)
                self.messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "name": call.name,
                        "content": result,
                    }
                )

        message = (
            f"Saya berhenti setelah {self.config.max_steps} langkah karena batas langkah tercapai. "
            "Coba persempit permintaan atau naikkan batas dengan --max-steps."
        )
        self.console.warn(message)
        self.messages.append({"role": "assistant", "content": message})
        self._trim()
        return message
