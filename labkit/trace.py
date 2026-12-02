"""trace.py — `call`, `run` and `session`: make a request, see it, add it up.

`call(params, provider=...)` is `client.messages.create(**params)` plus
observation, and nothing else (PLAN.md §3.2):

  1. the provider guard checks the request (providers.py)
  2. the request goes out through the real SDK client, unchanged
  3. the request, the response or error, and the priced usage render under
     the cell (render.py)
  4. one line is appended to logs/<date>.jsonl (log.py)
  5. the SDK's own `Message` comes back, untouched, so the reader's code works
     with real SDK types

`with run(name):` groups every call and stream made inside the block into one
numbered timeline with a total, for multi-call work: tool loops, agents,
prompt comparisons. `session()` shows the running total for the kernel.

No helper here changes a request. If labkit ever applies a default, it must
show it in the rendered request; today it applies none.

Limitation, on purpose: the current run is one module-level variable, so runs
do not nest. Notebooks run one cell at a time; keeping it simple keeps it
readable.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import anthropic
from anthropic.types import Message

from .client import base_url_for, client
from .log import append_log
from .providers import GuardError, Provider, check_request
from .render import CallView, display, esc, render_call, text_html, to_jsonable
from .usage import UsageSummary, format_cost, summarize_usage


@dataclass
class CallRecord:
    """What labkit remembers about each call, for timelines and totals."""

    label: str
    kind: str  # "call" or "stream"
    provider: Provider
    model: str
    stop_reason: str | None
    usage: UsageSummary | None
    duration_ms: float
    error: str | None


@dataclass
class _Run:
    name: str
    calls: list[CallRecord] = field(default_factory=list)


_current_run: _Run | None = None
_session_calls: list[CallRecord] = []


def call_title(kind: str, label: str | None) -> str:
    """The title above a call: "#2 turn 2 · run: tool loop"."""
    count = len(_current_run.calls) if _current_run else len(_session_calls)
    suffix = f" · run: {_current_run.name}" if _current_run else ""
    return f"#{count + 1} {label or kind}{suffix}"


def record_call(record: CallRecord) -> None:
    """Adds a finished call to the current run and the session totals."""
    if _current_run:
        _current_run.calls.append(record)
    _session_calls.append(record)


def current_run_name() -> str | None:
    """The name of the run in progress, for the log."""
    return _current_run.name if _current_run else None


def guard(params: dict[str, Any], provider: Provider, allow_unsupported: bool, title: str) -> list[str]:
    """Runs the provider guard. Returns its warnings, or renders the refusal
    and raises GuardError."""
    result = check_request(provider, params)
    if not result.errors:
        return result.warnings
    if allow_unsupported:
        return result.warnings + [f"sent anyway (allow_unsupported): {e}" for e in result.errors]
    body, text = render_call(
        CallView(
            title=title, provider=provider, base_url=base_url_for(provider), request=params,
            error={"type": "refused by labkit guard", "message": " | ".join(result.errors)},
            warnings=result.warnings, open=True,
        )
    )  # fmt: skip
    display(body, text)
    raise GuardError(result.errors)


def describe_error(error: BaseException) -> dict[str, Any]:
    """The fields worth showing from any error the SDK raises.

    API errors carry the HTTP status, the error body
    (`{"type": "error", "error": {"type", "message"}}`) and the request id,
    which is what Anthropic support asks for. Connection errors (Ollama not
    running, no network) have only a message.
    """
    described: dict[str, Any] = {"type": type(error).__name__, "message": str(error)}
    if isinstance(error, anthropic.APIStatusError):
        described["status"] = error.status_code
        body: dict[str, Any] = error.body if isinstance(error.body, dict) else {}
        raw = body.get("error")
        inner: dict[str, Any] = raw if isinstance(raw, dict) else {}
        described["type"] = inner.get("type", described["type"])
        described["message"] = inner.get("message", described["message"])
        described["request_id"] = error.request_id
    return described


def message_text(message: Message) -> str:
    """The text blocks of a message, joined. Filters by type rather than reading
    content[0], which may be a thinking or tool_use block."""
    return "".join(block.text for block in message.content if block.type == "text")


def _now() -> str:
    return datetime.now(UTC).isoformat()


def call(
    params: dict[str, Any],
    *,
    provider: Provider,
    label: str | None = None,
    allow_unsupported: bool = False,
    quiet: bool = False,
    open: bool = False,
) -> Message:
    """One non-streaming call, inspected and logged. Returns the SDK's Message.

    provider: "claude" or "local". Required, so every cell says where it went.
    label: a short name for the title, the timeline and the log.
    allow_unsupported: send to local even if the guard objects (demos only).
    quiet: render nothing (still logged and counted); for loops.
    open: start the request/response trees expanded.

    Errors are rendered and then re-raised unchanged, so `except
    anthropic.RateLimitError` in a notebook sees the real SDK error class.
    """
    title = call_title("call", label)
    warnings = guard(params, provider, allow_unsupported, title)
    started = time.perf_counter()
    try:
        # **params can not be checked against the SDK overloads, so name the
        # type: a non-streaming create returns a Message.
        message: Message = client(provider).messages.create(**params)
    except Exception as error:
        duration_ms = (time.perf_counter() - started) * 1000
        described = describe_error(error)
        record_call(
            CallRecord(
                label or "call",
                "call",
                provider,
                str(params.get("model")),
                None,
                None,
                duration_ms,
                described["message"],
            )
        )
        append_log({"ts": _now(), "provider": provider, "run": current_run_name(), "label": label,
                    "kind": "call", "request": to_jsonable(params), "error": described, "duration_ms": duration_ms})  # fmt: skip
        if not quiet:
            display(*render_call(CallView(title, provider, base_url_for(provider), params, error=described,
                                          duration_ms=duration_ms, warnings=warnings, open=True)))  # fmt: skip
        raise
    duration_ms = (time.perf_counter() - started) * 1000
    usage = summarize_usage(message.usage, message.model, provider)
    record_call(
        CallRecord(
            label or "call", "call", provider, message.model, message.stop_reason, usage, duration_ms, None
        )
    )
    append_log({"ts": _now(), "provider": provider, "run": current_run_name(), "label": label, "kind": "call",
                "request": to_jsonable(params), "response": to_jsonable(message), "usage": usage.__dict__,
                "duration_ms": duration_ms})  # fmt: skip
    if not quiet:
        display(*render_call(CallView(
            title, provider, base_url_for(provider), params, response=message, usage=usage,
            stop_reason=message.stop_reason, duration_ms=duration_ms, warnings=warnings,
            extra_html=text_html(message_text(message)), open=open,
        )))  # fmt: skip
    return message


def _totals(calls: list[CallRecord]) -> dict[str, Any]:
    totals: dict[str, Any] = {"calls": len(calls), "input": 0, "output": 0, "cache_write": 0,
                              "cache_read": 0, "cost": 0.0, "unpriced": False}  # fmt: skip
    for c in calls:
        if not c.usage:
            continue
        totals["input"] += c.usage.input
        totals["output"] += c.usage.output
        totals["cache_write"] += c.usage.cache_write_5m + c.usage.cache_write_1h
        totals["cache_read"] += c.usage.cache_read
        if c.usage.cost is None:
            totals["unpriced"] = True
        else:
            totals["cost"] += c.usage.cost
    return totals


def _timeline(title: str, calls: list[CallRecord], note: str = "") -> tuple[str, str]:
    t = _totals(calls)
    rows = []
    for i, c in enumerate(calls, 1):
        u = c.usage
        stop = '<span class="tag bad">error</span>' if c.error else esc(c.stop_reason or "")
        cells = [str(u.input), str(u.output), str(u.cache_write_5m + u.cache_write_1h), str(u.cache_read),
                 format_cost(u.cost)] if u else [""] * 5  # fmt: skip
        rows.append(
            f'<tr><td>{i}</td><td>{esc(c.label)} <span class="dim">{c.provider} · {esc(c.model)}</span></td>'
            f"<td>{stop}</td>"
            + "".join(f"<td>{cell}</td>" for cell in cells)
            + f"<td>{round(c.duration_ms)}</td></tr>"
        )
    total_cost = format_cost(t["cost"]) + (" + unpriced" if t["unpriced"] else "")
    body = (
        f'<div class="lk"><div><b>{esc(title)}</b> <span class="dim">{esc(note)}</span></div><table>'
        "<tr><th>#</th><th>call</th><th>stop</th><th>in</th><th>out</th><th>cache w</th>"
        f"<th>cache r</th><th>cost</th><th>ms</th></tr>{''.join(rows)}"
        f"<tr><td></td><td><b>total ({len(calls)} calls)</b></td><td></td><td>{t['input']}</td>"
        f"<td>{t['output']}</td><td>{t['cache_write']}</td><td>{t['cache_read']}</td>"
        f"<td><b>{total_cost}</b></td><td></td></tr></table></div>"
    )
    text = (
        f"{title}: {len(calls)} calls · in {t['input']} · out {t['output']} · "
        f"cache w {t['cache_write']} · cache r {t['cache_read']} · {total_cost}"
    )
    return body, text


@contextmanager
def run(name: str) -> Iterator[None]:
    """Groups every call and stream inside the `with` block into one numbered
    timeline with totals, rendered when the block ends (or fails)."""
    global _current_run
    if _current_run:
        raise RuntimeError(f'run("{name}") started inside run("{_current_run.name}")')
    _current_run = _Run(name)
    finished = _current_run
    try:
        yield
    except BaseException:
        display(*_timeline(f"run: {name}", finished.calls, "(stopped by an error)"))
        raise
    else:
        display(*_timeline(f"run: {name}", finished.calls))
    finally:
        _current_run = None


def session() -> dict[str, Any]:
    """Shows every call since the kernel started, with totals, and returns the
    totals. Restarting the kernel resets it; logs/ keeps the history."""
    display(*_timeline("session", _session_calls, "since the kernel started"))
    return _totals(_session_calls)
