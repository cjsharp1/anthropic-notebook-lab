"""fake_api.py — a scripted stand-in for the Messages API, for watching retries.

Real rate limits and overloads cannot be ordered on demand, and waiting for
one wastes time and money. This module runs a tiny HTTP server on 127.0.0.1
(loopback only, gone when the `with` block ends) that answers
`POST /v1/messages` from a script you write: "529, then 529, then a normal
reply". The real SDK client talks to it, so what you observe (how many
attempts, how long between them, which exception surfaces) is exactly the
SDK's own retry behavior. Notebook 11 uses it (DVF-2.4).

    with FakeAPI([error(529, "overloaded_error"), ok()]) as api:
        reply = api.client(max_retries=2).messages.create(...)
        print(api.attempts)          # one entry per HTTP attempt

The last scripted response repeats once the script runs out. Streaming
responses (`sse_ok`, `sse_fail_midway`) send server-sent events, including
an `error` event after a 200 status, which is how a real overload can arrive
partway through a stream.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import anthropic


@dataclass
class Scripted:
    """One scripted response: status, headers, a JSON body or SSE events, and a delay."""

    status: int = 200
    body: dict[str, Any] | None = None
    events: list[tuple[str, dict[str, Any]]] | None = None  # (event name, data) for SSE
    headers: dict[str, str] = field(default_factory=dict)
    delay: float = 0.0  # seconds to wait before answering (to trigger client timeouts)


def _message(text: str) -> dict[str, Any]:
    return {
        "id": "msg_fake", "type": "message", "role": "assistant", "model": "fake-model",
        "content": [{"type": "text", "text": text}], "stop_reason": "end_turn", "stop_sequence": None,
        "usage": {"input_tokens": 5, "output_tokens": 3},
    }  # fmt: skip


def ok(text: str = "ok", delay: float = 0.0) -> Scripted:
    """A normal 200 reply with one text block."""
    return Scripted(200, _message(text), delay=delay)


def error(status: int, error_type: str, headers: dict[str, str] | None = None) -> Scripted:
    """An API error response in Anthropic's format, e.g. error(529, "overloaded_error")."""
    body = {"type": "error", "error": {"type": error_type, "message": f"fake {error_type}"}}
    return Scripted(status, body, headers=headers or {})


def _start_events(text_parts: list[str]) -> list[tuple[str, dict[str, Any]]]:
    shell = {**_message(""), "content": [], "stop_reason": None}
    events: list[tuple[str, dict[str, Any]]] = [
        ("message_start", {"type": "message_start", "message": shell}),
        (
            "content_block_start",
            {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        ),
    ]
    for part in text_parts:
        events.append(
            (
                "content_block_delta",
                {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": part}},
            )
        )
    return events


def sse_ok(text_parts: list[str]) -> Scripted:
    """A complete streamed reply, one text delta per part."""
    events = _start_events(text_parts) + [
        ("content_block_stop", {"type": "content_block_stop", "index": 0}),
        ("message_delta", {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None}, "usage": {"output_tokens": len(text_parts)}}),
        ("message_stop", {"type": "message_stop"}),
    ]  # fmt: skip
    return Scripted(200, events=events)


def sse_fail_midway(text_parts: list[str], error_type: str = "overloaded_error") -> Scripted:
    """A stream that sends some text, then an `error` event, with HTTP status 200."""
    events = _start_events(text_parts) + [
        (
            "error",
            {"type": "error", "error": {"type": error_type, "message": f"fake {error_type} mid-stream"}},
        ),
    ]
    return Scripted(200, events=events)


class FakeAPI:
    """A loopback HTTP server answering from a script; use as a context manager."""

    def __init__(self, script: list[Scripted]) -> None:
        self.script = list(script)
        self.attempts: list[dict[str, Any]] = []  # one per HTTP request received
        self._started = 0.0
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802 (http.server's naming)
                length = int(self.headers.get("content-length", 0))
                self.rfile.read(length)
                index = min(len(fake.attempts), len(fake.script) - 1)
                reply = fake.script[index]
                fake.attempts.append(
                    {"at": round(time.perf_counter() - fake._started, 2), "status": reply.status}
                )
                time.sleep(reply.delay)
                try:
                    self._answer(reply)
                except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                    pass  # the client gave up (a timeout test): nothing left to answer

            def _answer(self, reply: Scripted) -> None:
                self.send_response(reply.status)
                for name, value in reply.headers.items():
                    self.send_header(name, value)
                if reply.events is not None:
                    self.send_header("content-type", "text/event-stream")
                    self.end_headers()
                    for name, data in reply.events:
                        self.wfile.write(f"event: {name}\ndata: {json.dumps(data)}\n\n".encode())
                        self.wfile.flush()
                else:
                    payload = json.dumps(reply.body or {}).encode()
                    self.send_header("content-type", "application/json")
                    self.send_header("content-length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)

            def log_message(self, format: str, *args: Any) -> None:  # silence request logging
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"

    def client(self, **options: Any) -> anthropic.Anthropic:
        """A real SDK client pointed at this server. Options pass through
        (max_retries, timeout)."""
        return anthropic.Anthropic(api_key="fake-key", base_url=self.url, **options)

    def __enter__(self) -> FakeAPI:
        self._started = time.perf_counter()
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()
