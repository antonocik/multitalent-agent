from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from multitalent_agent.llm import LLMClient


class _Handler(BaseHTTPRequestHandler):
    mode = "json"

    def do_GET(self):
        body = json.dumps({"data": [{"id": "model-a"}, {"id": "model-b"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length)
        if self.mode == "json":
            body = json.dumps(
                {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": "jawaban json",
                                "tool_calls": [
                                    {
                                        "id": "call_9",
                                        "type": "function",
                                        "function": {"name": "get_datetime", "arguments": "{}"},
                                    }
                                ],
                            }
                        }
                    ]
                }
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        chunks = [
            {"choices": [{"delta": {"content": "Halo "}}]},
            {"choices": [{"delta": {"content": "SSE"}}]},
        ]
        for chunk in chunks:
            self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode())
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()

    def log_message(self, *args):
        pass


def _run_with_server(mode, callback):
    handler = type("Handler", (_Handler,), {"mode": mode})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        return callback(f"http://127.0.0.1:{server.server_port}/v1")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_stream_falls_back_to_json(make_config):
    def run(base_url):
        client = LLMClient(make_config(provider="custom", base_url=base_url, stream=True))
        try:
            content, calls = client.chat([{"role": "user", "content": "halo"}], tools=[])
            return content, calls
        finally:
            client.close()

    content, calls = _run_with_server("json", run)
    assert content == "jawaban json"
    assert calls[0].name == "get_datetime"
    assert calls[0].id == "call_9"


def test_stream_parses_sse(make_config):
    tokens = []

    def run(base_url):
        client = LLMClient(make_config(provider="custom", base_url=base_url, stream=True))
        try:
            return client.chat([{"role": "user", "content": "halo"}], tools=[], on_token=tokens.append)
        finally:
            client.close()

    content, calls = _run_with_server("sse", run)
    assert content == "Halo SSE"
    assert tokens == ["Halo ", "SSE"]
    assert calls == []


def test_list_models(make_config):
    def run(base_url):
        client = LLMClient(make_config(provider="custom", base_url=base_url))
        try:
            return client.list_models()
        finally:
            client.close()

    assert _run_with_server("json", run) == ["model-a", "model-b"]
