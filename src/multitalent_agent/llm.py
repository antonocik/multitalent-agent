from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

import httpx

from .config import Config

OnToken = Optional[Callable[[str], None]]


class LLMError(RuntimeError):
    """Kesalahan yang bisa ditampilkan langsung ke pengguna."""


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: Dict[str, Any]

    def as_message(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "type": "function",
            "function": {
                "name": self.name,
                "arguments": json.dumps(self.arguments, ensure_ascii=False),
            },
        }


class LLMClient:
    def __init__(self, config: Config, timeout: float = 180.0) -> None:
        self.config = config
        self.timeout = timeout
        self._client = httpx.Client(
            timeout=httpx.Timeout(timeout, connect=20.0),
            follow_redirects=True,
            headers={"User-Agent": "MTA-MultiTalentAgent/1.0"},
        )

    def close(self) -> None:
        self._client.close()

    @property
    def endpoint(self) -> str:
        base = self.config.base_url.rstrip("/")
        return base + "/chat/completions"

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        key = self.config.resolved_api_key()
        if key:
            headers["Authorization"] = f"Bearer {key}"
        if self.config.provider == "openrouter":
            headers.setdefault("HTTP-Referer", "https://github.com/multitalent-agent")
            headers.setdefault("X-Title", "MTA Multi-Talent Agent")
        return headers

    def _payload(self, messages: List[Dict[str, Any]], tools: List[Dict[str, Any]], stream: bool) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "temperature": self.config.temperature,
            "stream": stream,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        return payload

    def _friendly_http_error(self, exc: httpx.HTTPStatusError) -> LLMError:
        response = exc.response
        detail = ""
        try:
            body = response.json()
            if isinstance(body, dict):
                err = body.get("error", body)
                if isinstance(err, dict):
                    detail = str(err.get("message", ""))[:400]
                elif isinstance(err, str):
                    detail = err[:400]
        except Exception:
            detail = response.text[:400] if response.text else ""
        hints = {
            401: "API key salah atau tidak aktif. Jalankan 'mta setup'.",
            403: "Akses ditolak oleh provider (cek region/model/permission).",
            404: "Model atau base URL tidak ditemukan. Cek 'mta config'.",
            429: "Rate limit / kuota habis. Tunggu sebentar atau ganti model.",
        }
        hint = hints.get(response.status_code, "")
        parts = [f"HTTP {response.status_code} dari {self.config.provider}"]
        if detail:
            parts.append(detail)
        if hint:
            parts.append(hint)
        return LLMError(" - ".join(parts))

    def _request(self, payload: Dict[str, Any], on_token: OnToken = None) -> Tuple[str, List[ToolCall]]:
        if payload["stream"]:
            return self._stream_request(payload, on_token)
        return self._plain_request(payload)

    def _with_retries(self, func: Callable[[], Tuple[str, List[ToolCall]]]) -> Tuple[str, List[ToolCall]]:
        delay = 1.5
        last_error: Optional[Exception] = None
        for attempt in range(3):
            try:
                return func()
            except LLMError:
                raise
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                    last_error = exc
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise self._friendly_http_error(exc) from exc
            except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
                last_error = exc
                if attempt < 2:
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise LLMError(
                    f"Tidak bisa terhubung ke {self.config.base_url}. "
                    "Periksa koneksi internet atau apakah server lokal (Ollama/LM Studio) berjalan."
                ) from exc
            except httpx.TimeoutException as exc:
                last_error = exc
                if attempt < 2:
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise LLMError("Permintaan ke LLM timeout. Coba lagi atau naikkan timeout.") from exc
            except httpx.HTTPError as exc:
                raise LLMError(f"Kesalahan jaringan: {exc}") from exc
        raise LLMError(f"Gagal menghubungi LLM: {last_error}")

    def _plain_request(self, payload: Dict[str, Any]) -> Tuple[str, List[ToolCall]]:
        response = self._client.post(self.endpoint, json=payload, headers=self._headers())
        response.raise_for_status()
        try:
            data = response.json()
        except ValueError as exc:
            raise LLMError(f"Respons bukan JSON: {response.text[:300]}") from exc
        return self._parse_message(data)

    def _parse_message(self, data: Dict[str, Any]) -> Tuple[str, List[ToolCall]]:
        try:
            message = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"Format respons LLM tidak dikenal: {str(data)[:300]}") from exc
        content = message.get("content") or ""
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        calls: List[ToolCall] = []
        for index, item in enumerate(message.get("tool_calls") or []):
            function = item.get("function") or {}
            raw_args = function.get("arguments") or "{}"
            if isinstance(raw_args, dict):
                args = raw_args
            else:
                try:
                    args = json.loads(raw_args)
                except json.JSONDecodeError:
                    args = {"_raw": raw_args}
            if not isinstance(args, dict):
                args = {"value": args}
            calls.append(
                ToolCall(
                    id=item.get("id") or f"call_{index}",
                    name=function.get("name") or "",
                    arguments=args,
                )
            )
        return content, calls

    def _stream_request(self, payload: Dict[str, Any], on_token: OnToken) -> Tuple[str, List[ToolCall]]:
        content_parts: List[str] = []
        calls: Dict[int, Dict[str, Any]] = {}
        with self._client.stream("POST", self.endpoint, json=payload, headers=self._headers()) as response:
            if response.status_code >= 400:
                response.read()
                response.raise_for_status()
            content_type = response.headers.get("content-type", "").lower()
            if "text/event-stream" not in content_type:
                # Sebagian server lokal mengabaikan stream=true dan mengirim JSON biasa.
                body = response.read()
                try:
                    return self._parse_message(json.loads(body))
                except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                    raise LLMError(f"Respons bukan SSE/JSON yang valid: {body[:300]!r}") from exc
            for line in response.iter_lines():
                if not line:
                    continue
                line = line.strip()
                if line.startswith("data:"):
                    line = line[5:].strip()
                if line == "[DONE]":
                    break
                try:
                    chunk = json.loads(line)
                except json.JSONDecodeError:
                    continue
                choices = chunk.get("choices") or []
                if not choices:
                    continue
                delta = choices[0].get("delta") or {}
                text = delta.get("content")
                if isinstance(text, list):
                    text = "".join(part.get("text", "") for part in text if isinstance(part, dict))
                if text:
                    content_parts.append(text)
                    if on_token:
                        on_token(text)
                for item in delta.get("tool_calls") or []:
                    index = item.get("index", 0)
                    slot = calls.setdefault(
                        index,
                        {"id": "", "name": "", "arguments": ""},
                    )
                    if item.get("id") and not slot["id"]:
                        slot["id"] = item["id"]
                    function = item.get("function") or {}
                    if function.get("name") and not slot["name"]:
                        slot["name"] = function["name"]
                    if function.get("arguments"):
                        slot["arguments"] += function["arguments"]
        tool_calls: List[ToolCall] = []
        for index in sorted(calls):
            slot = calls[index]
            try:
                args = json.loads(slot["arguments"]) if slot["arguments"] else {}
            except json.JSONDecodeError:
                args = {"_raw": slot["arguments"]}
            if not isinstance(args, dict):
                args = {"value": args}
            tool_calls.append(
                ToolCall(
                    id=slot["id"] or f"call_{index}",
                    name=slot["name"],
                    arguments=args,
                )
            )
        return "".join(content_parts), tool_calls

    def chat(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        on_token: OnToken = None,
    ) -> Tuple[str, List[ToolCall]]:
        payload = self._payload(messages, tools or [], self.config.stream)
        return self._with_retries(lambda: self._request(payload, on_token))

    def list_models(self) -> List[str]:
        base = self.config.base_url.rstrip("/")
        url = base + "/models"
        response = self._client.get(url, headers=self._headers(), timeout=20.0)
        response.raise_for_status()
        data = response.json()
        items = data.get("data", data if isinstance(data, list) else [])
        models = []
        for item in items:
            if isinstance(item, dict):
                models.append(str(item.get("id") or item.get("name") or ""))
            elif isinstance(item, str):
                models.append(item)
        return [m for m in models if m]
