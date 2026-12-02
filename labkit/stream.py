"""stream.py — `stream(params, provider=...)`: a streaming call, shown live.

Streaming sends the response as server-sent events instead of one JSON body.
The order is fixed, and it is what notebook 03 teaches (DVF-2.1, DVF-2.4):

  message_start
  content_block_start → content_block_delta × n → content_block_stop
    (once per content block: text, thinking, tool_use...)
  message_delta   (stop_reason and the final output token count arrive HERE)
  message_stop

The classic bug is reading `stop_reason` or usage from `message_start`, where
they are still empty, or never handling `message_delta` at all.

This helper uses the SDK's `client.messages.stream(**params)` and its
`get_final_message()`, exactly as a reader would. While events arrive it
updates one display in place with the text so far; when the stream ends it
replaces that with the full view: summary, text, a compact list of the events
in order, the request and the final message.

One Python-specific detail: the SDK's MessageStream yields the API's raw
events *plus* convenience events it synthesizes (`text`, `thinking`,
`input_json`, `citation`, `signature`). The event list here shows only the
raw API events, the ones that actually came over the wire; `on_event` also
receives only those.

The rendered request shows `stream: true`. The reader did not write that
field: `messages.stream()` adds it, and labkit shows it because no change to
a request may be hidden (PLAN.md §5).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from anthropic.types import Message, RawMessageStreamEvent

from .client import base_url_for, client
from .log import append_log
from .providers import Provider
from .render import CallView, display, esc, render_call, text_html, to_jsonable, update_display
from .trace import CallRecord, _now, call_title, current_run_name, describe_error, guard, record_call
from .usage import summarize_usage

RAW_EVENT_TYPES = {
    "message_start",
    "content_block_start",
    "content_block_delta",
    "content_block_stop",
    "message_delta",
    "message_stop",
    "ping",
    "error",
}
"""Event types the API itself sends. Everything else from MessageStream is an
SDK convenience."""

_LIVE_UPDATE_SECONDS = 0.12  # how often the live display refreshes


def event_name(event: Any) -> str:
    """An event's name with its block or delta type: "content_block_delta:text_delta"."""
    if event.type == "content_block_start":
        return f"{event.type}:{event.content_block.type}"
    if event.type == "content_block_delta":
        return f"{event.type}:{event.delta.type}"
    return str(event.type)


def compact_events(names: list[str]) -> list[str]:
    """Collapses runs of the same event (twelve text deltas become one entry
    "×12") while keeping the order, which is the lesson."""
    out: list[str] = []
    for name in names:
        if out and out[-1].split(" ×")[0] == name:
            head, _, count = out[-1].partition(" ×")
            out[-1] = f"{head} ×{int(count or 1) + 1}"
        else:
            out.append(name)
    return out


def _events_html(names: list[str]) -> str:
    items = "".join(f"<div>{esc(e)}</div>" for e in compact_events(names))
    return (
        f'<details><summary><b>events</b> <span class="dim">({len(names)}, in order)'
        f"</span></summary>{items}</details>"
    )


def stream(
    params: dict[str, Any],
    *,
    provider: Provider,
    label: str | None = None,
    allow_unsupported: bool = False,
    quiet: bool = False,
    open: bool = False,
    on_event: Callable[[RawMessageStreamEvent], None] | None = None,
) -> Message:
    """A streaming call, shown live, inspected and logged. Returns the final
    Message (the SDK's own `get_final_message()`). Takes the same options as
    `call`, plus `on_event`, called with every raw API event as it arrives."""
    title = call_title("stream", label)
    warnings = guard(params, provider, allow_unsupported, title)
    shown_request = {**params, "stream": True}
    names: list[str] = []
    text = ""
    handle = None if quiet else display(
        f'<div class="lk"><b>{esc(title)}</b> <span class="dim">streaming…</span></div>',
        f"{title} streaming…", updatable=True,
    )  # fmt: skip
    started = last_update = time.perf_counter()
    try:
        with client(provider).messages.stream(**params) as message_stream:
            for event in message_stream:
                if event.type not in RAW_EVENT_TYPES:
                    continue
                if on_event:
                    on_event(event)  # type: ignore[arg-type]
                names.append(event_name(event))
                if event.type == "content_block_delta" and event.delta.type == "text_delta":
                    text += event.delta.text
                    if handle and time.perf_counter() - last_update > _LIVE_UPDATE_SECONDS:
                        last_update = time.perf_counter()
                        update_display(
                            handle,
                            f'<div class="lk"><b>{esc(title)}</b> <span class="dim">streaming… '
                            f"{len(names)} events</span>{text_html(text)}</div>",
                            text,
                        )
            message = message_stream.get_final_message()
    except Exception as error:
        # A stream can fail after some text has arrived (a dropped connection,
        # an overloaded error mid-flight). Show what arrived before the failure.
        duration_ms = (time.perf_counter() - started) * 1000
        described = describe_error(error)
        record_call(
            CallRecord(
                label or "stream",
                "stream",
                provider,
                str(params.get("model")),
                None,
                None,
                duration_ms,
                described["message"],
            )
        )
        append_log({"ts": _now(), "provider": provider, "run": current_run_name(), "label": label, "kind": "stream",
                    "request": to_jsonable(shown_request), "duration_ms": duration_ms,
                    "error": {**described, "partial_text": text, "events": compact_events(names)}})  # fmt: skip
        if not quiet:
            body, plain = render_call(CallView(
                title, provider, base_url_for(provider), shown_request, error=described,
                duration_ms=duration_ms, warnings=warnings,
                extra_html=(text_html(text) if text else "") + _events_html(names), open=True,
            ))  # fmt: skip
            _finish(handle, body, plain)
        raise
    duration_ms = (time.perf_counter() - started) * 1000
    usage = summarize_usage(message.usage, message.model, provider)
    record_call(
        CallRecord(
            label or "stream",
            "stream",
            provider,
            message.model,
            message.stop_reason,
            usage,
            duration_ms,
            None,
        )
    )
    append_log({"ts": _now(), "provider": provider, "run": current_run_name(), "label": label, "kind": "stream",
                "request": to_jsonable(shown_request), "usage": usage.__dict__, "duration_ms": duration_ms,
                "response": {"message": to_jsonable(message), "events": compact_events(names)}})  # fmt: skip
    if not quiet:
        body, plain = render_call(CallView(
            title, provider, base_url_for(provider), shown_request, response=message, usage=usage,
            stop_reason=message.stop_reason, duration_ms=duration_ms,
            warnings=warnings + ["`stream: true` was added by messages.stream()"],
            extra_html=text_html(text) + _events_html(names), open=open,
        ))  # fmt: skip
        _finish(handle, body, plain)
    return message


def _finish(handle: Any, body: str, plain: str) -> None:
    """Replaces the live display with the final view (or prints it in a script)."""
    if handle is None:
        print(plain)
    else:
        update_display(handle, body, plain)
