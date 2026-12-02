"""render.py — renders requests, responses and usage as HTML under a cell.

This is the "see behind the scenes" half of the lab (PLAN.md §1). Every call
made through labkit shows, under the cell that made it:

  - a one-line summary: provider, model, stop_reason, tokens, cost, time
  - the request as sent, as a collapsible JSON tree
  - the response (or the error), as a collapsible JSON tree

The summary line is the part to read first. The trees are there when the
summary raises a question ("why max_tokens?", "where did the cache read come
from?").

Rendering uses IPython's display system: `display(..., display_id=True)`
returns a handle, and `handle.update(...)` replaces that output in place,
which is how streamed text appears live. Outside a notebook (a plain
`python` run), the same functions print a plain-text summary instead, so
labkit can be exercised from a script.

Named render.py rather than inspect.py so it can never be confused with
Python's standard `inspect` module.

Styling uses only semi-transparent grays and inherited text color, so it reads
in light and dark editor themes alike.
"""

from __future__ import annotations

import html
import json
from dataclasses import dataclass, field
from typing import Any

from .usage import PRICES_CHECKED, UsageSummary, format_cost

# ---------------------------------------------------------------------------
# Display plumbing
# ---------------------------------------------------------------------------


def in_notebook() -> bool:
    """True when running inside a Jupyter kernel (not a script or a terminal)."""
    try:
        from IPython import get_ipython
    except ImportError:
        return False
    shell = get_ipython()
    return shell is not None and "IPKernelApp" in shell.config


def display(html_body: str, text: str, *, updatable: bool = False) -> Any:
    """Shows HTML under the current cell; `text` is what a plain-text viewer or
    a script sees instead. With `updatable=True`, returns a handle for
    `update_display`. Outside a notebook, prints `text` and returns None."""
    if not in_notebook():
        print(text)
        return None
    from IPython.display import display as ipython_display

    bundle = {"text/html": _STYLE + html_body, "text/plain": text}
    return ipython_display(bundle, raw=True, display_id=updatable or None)


def update_display(handle: Any, html_body: str, text: str) -> None:
    """Replaces an output shown earlier by `display(..., updatable=True)`."""
    if handle is None:
        return  # a script gets only the final output
    handle.update({"text/html": _STYLE + html_body, "text/plain": text}, raw=True)


# ---------------------------------------------------------------------------
# HTML building blocks
# ---------------------------------------------------------------------------

_STYLE = """<style>
.lk{font:12px/1.45 ui-monospace,SFMono-Regular,Consolas,monospace;margin:4px 0}
.lk details{margin-left:14px}
.lk summary{cursor:pointer;margin-left:-14px}
.lk .k{opacity:.7}
.lk .s{white-space:pre-wrap;word-break:break-word}
.lk .dim{opacity:.6}
.lk .line{padding:4px 8px;border:1px solid rgba(127,127,127,.35);border-radius:4px}
.lk .tag{display:inline-block;padding:0 6px;border-radius:3px;background:rgba(127,127,127,.18);margin-right:6px}
.lk .bad{background:rgba(220,60,60,.25)}
.lk .warn{background:rgba(230,160,30,.25)}
.lk .good{background:rgba(60,170,90,.22)}
.lk .text{white-space:pre-wrap;padding:6px 8px;border-left:3px solid rgba(127,127,127,.4);margin:6px 0;font-family:inherit}
.lk table{border-collapse:collapse}
.lk td,.lk th{padding:2px 8px;border-bottom:1px solid rgba(127,127,127,.25);text-align:right}
.lk td:nth-child(2),.lk th:nth-child(2){text-align:left}
</style>"""

_MAX_STRING = 400
"""Strings longer than this are cut in the tree (base64 images, documents)."""


def esc(text: object) -> str:
    """Escapes text for HTML. Every string from a request or response goes
    through this."""
    return html.escape(str(text), quote=True)


def to_jsonable(value: Any) -> Any:
    """Plain JSON data from anything labkit shows or logs. SDK objects are
    Pydantic models; they are dumped exactly as the API sent them."""
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def json_tree(value: Any, open_depth: int = 1, depth: int = 0) -> str:
    """A value as a collapsible tree. Containers deeper than `open_depth` start
    collapsed. Long strings are shortened, with their full length shown, so a
    base64 image does not fill the screen."""
    if isinstance(value, str):
        if len(value) > _MAX_STRING:
            return (
                f'<span class="s">"{esc(value[:_MAX_STRING])}…"</span> '
                f'<span class="dim">({len(value)} chars)</span>'
            )
        return f'<span class="s">{esc(json.dumps(value, ensure_ascii=False))}</span>'
    if not isinstance(value, (dict, list)):
        return esc(json.dumps(value))
    items = list(value.items()) if isinstance(value, dict) else list(enumerate(value))
    if not items:
        return "{}" if isinstance(value, dict) else "[]"
    rows = "".join(
        f'<div><span class="k">{esc(key)}:</span> {json_tree(item, open_depth, depth + 1)}</div>'
        for key, item in items
    )
    label = f"{{{len(items)} keys}}" if isinstance(value, dict) else f"[{len(items)}]"
    is_open = " open" if depth < open_depth else ""
    return f'<details{is_open}><summary class="dim">{label}</summary>{rows}</details>'


def _section(title: str, value: Any, is_open: bool) -> str:
    return (
        f"<details{' open' if is_open else ''}><summary><b>{esc(title)}</b></summary>"
        f"{json_tree(to_jsonable(value), 1)}</details>"
    )


# ---------------------------------------------------------------------------
# Summary line and full call rendering
# ---------------------------------------------------------------------------

_ATTENTION_STOPS = {"max_tokens", "refusal", "model_context_window_exceeded", "pause_turn"}


def summary_line(usage: UsageSummary, stop_reason: str | None, duration_ms: float) -> tuple[str, str]:
    """The one-line summary, as (html, text)."""
    stop = stop_reason or "?"
    stop_class = "warn" if stop in _ATTENTION_STOPS else "good"
    writes = usage.cache_write_5m + usage.cache_write_1h
    parts = [
        f"in {usage.input}",
        f"out {usage.output}",
        f"cache write {writes}" + (f" (1h: {usage.cache_write_1h})" if usage.cache_write_1h else ""),
        f"cache read {usage.cache_read}",
    ]
    if usage.provider == "local":
        cost_html = cost_text = "$0.00 (local)"
    else:
        cost_text = format_cost(usage.cost)
        cost_html = f'{cost_text} <span class="dim">(prices {PRICES_CHECKED})</span>'
    notes_html = f' <span class="dim">· {esc(" · ".join(usage.notes))}</span>' if usage.notes else ""
    html_line = (
        f'<div class="line"><span class="tag">{usage.provider}</span>'
        f'<span class="tag">{esc(usage.model)}</span>'
        f'<span class="tag {stop_class}">stop: {esc(stop)}</span>'
        f"{' · '.join(parts)} · <b>{cost_html}</b> · {round(duration_ms)} ms{notes_html}</div>"
    )
    text_line = (
        f"[{usage.provider}] {usage.model} · stop: {stop} · {' · '.join(parts)} · "
        f"{cost_text} · {round(duration_ms)} ms" + (" · " + " · ".join(usage.notes) if usage.notes else "")
    )
    return html_line, text_line


@dataclass
class CallView:
    """Everything needed to render one call."""

    title: str
    provider: str
    base_url: str
    request: Any
    response: Any = None
    error: dict[str, Any] | None = None
    usage: UsageSummary | None = None
    stop_reason: str | None = None
    duration_ms: float = 0
    warnings: list[str] = field(default_factory=list)
    extra_html: str = ""  # between the summary and the trees (text, events)
    open: bool = False  # start the request/response trees expanded


def render_call(view: CallView) -> tuple[str, str]:
    """Renders one call as (html, text)."""
    lines: list[str] = []
    texts = [view.title]
    if view.usage:
        line_html, line_text = summary_line(view.usage, view.stop_reason, view.duration_ms)
        lines.append(line_html)
        texts.append(line_text)
    if view.error:
        head = " ".join(str(view.error[k]) for k in ("status", "type") if view.error.get(k))
        request_id = view.error.get("request_id")
        lines.append(
            f'<div class="line"><span class="tag bad">error {esc(head)}</span>'
            f"{esc(view.error['message'])}"
            + (f' <span class="dim">· request-id {esc(request_id)}</span>' if request_id else "")
            + "</div>"
        )
        texts.append(f"error {head}: {view.error['message']}")
    for warning in view.warnings:
        lines.append(f'<div class="line"><span class="tag warn">note</span>{esc(warning)}</div>')
        texts.append(f"note: {warning}")
    lines.append(view.extra_html)
    lines.append(
        f'<div class="dim">POST {esc(view.base_url)}/v1/messages · key sent in a header, never shown</div>'
    )
    lines.append(_section("request", view.request, view.open))
    if view.response is not None:
        lines.append(_section("response", view.response, view.open))
    body = f'<div class="lk"><div><b>{esc(view.title)}</b></div>{"".join(lines)}</div>'
    return body, "\n".join(texts)


def text_html(text: str) -> str:
    """The answer text itself, as a quoted block."""
    return f'<div class="text">{esc(text) or "<span class=dim>(no text)</span>"}</div>'


def show(value: Any, title: str = "value") -> None:
    """Shows any value (SDK objects included) as a collapsible tree."""
    data = to_jsonable(value)
    display(
        f'<div class="lk">{_section(title, data, True)}</div>',
        f"{title}: {json.dumps(data, indent=2, ensure_ascii=False)}",
    )
