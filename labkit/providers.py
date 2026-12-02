"""providers.py — the two providers the lab talks to, and the guard that stops a
local run from teaching the wrong lesson.

The lab sends the same Messages API request either to Claude or to a local
model in Ollama, which serves a subset of the same API at /v1/messages
(PLAN.md §2). That makes local runs free practice. The danger is what Ollama
does with features it does not support: step 0 found it silently ACCEPTS and
IGNORES most of them (`tool_choice`, `output_config`, `cache_control`,
PDFs...), and happily accepts requests that Claude rejects (sampling
parameters, prefill, `budget_tokens` thinking). PLAN.md §11 D7.

A silent no-op teaches that the feature does nothing, or that the request is
fine. So before anything goes to the local provider, `check_request` looks at
its fields and refuses, with a message that says what Claude would do instead.
On the Claude provider it checks nothing: Claude's own 400s are the lesson
there, and labkit shows them as they arrive.

The guard is keyed on request fields, not on which notebook is running, so a
reader experimenting in the scratch notebook gets the same protection.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Literal

Provider = Literal["claude", "local"]
"""Where a request goes. A knob in every notebook."""

DEFAULT_MODELS: dict[str, dict[str, str]] = {
    # Claude: Haiku 5.5, the cheapest current model; its 512-token cache
    # minimum keeps caching demos small (PLAN.md §6.2).
    "claude": {"text": "claude-haiku-5-5", "vision": "claude-haiku-5-5"},
    # Local: llama3.2:3b does not think, so a small max_tokens is not used up
    # before it answers; qwen3.5:4b reads images. .env can override both.
    "local": {"text": "llama3.2:3b", "vision": "qwen3.5:4b"},
}
"""Default model per provider and job: the cheapest that shows each concept."""

CLAUDE_BASE_URL = "https://api.anthropic.com"
"""Claude's public API. Pinned on purpose: see client.py."""

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
"""Where Ollama listens unless .env says otherwise."""

# Claude models that still accept prefill and thinking.budget_tokens; newer
# ones reject both with a 400 (PLAN.md §11 D5). Used to word the guard's
# message, since a local run has no Claude model to ask.
_LEGACY_CLAUDE_MODELS = ["claude-haiku-4-5-20251001", "claude-opus-4-5-20251101"]


@dataclass
class GuardResult:
    """What the guard found. Errors stop the request; warnings are shown."""

    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class GuardError(Exception):
    """Raised when the guard refuses a request. `reasons` lists every problem."""

    def __init__(self, reasons: list[str]) -> None:
        self.reasons = reasons
        super().__init__(
            "labkit refused to send this request to the local provider:\n"
            + "\n".join(f"  - {reason}" for reason in reasons)
            + '\n\nSwitch the provider knob to "claude", or pass '
            "allow_unsupported=True to send it anyway and watch Ollama ignore it."
        )


def _blocks(params: dict[str, Any]) -> list[Any]:
    """Every content block in the request: system blocks, message blocks, tools."""
    found: list[Any] = []
    if isinstance(params.get("system"), list):
        found += params["system"]
    for message in params.get("messages", []):
        if isinstance(message.get("content"), list):
            found += message["content"]
    found += params.get("tools") or []
    return found


def _get(block: Any, key: str) -> Any:
    """A field of a block that may be a dict or an SDK object."""
    return block.get(key) if isinstance(block, dict) else getattr(block, key, None)


def check_request(provider: Provider, params: dict[str, Any]) -> GuardResult:
    """Checks a request against what the provider really does with it.

    Returns errors (refuse) and warnings (send, but say so). For the Claude
    provider both lists are empty: the API answers for itself.
    """
    result = GuardResult()
    if provider == "claude":
        return result
    errors, warnings = result.errors, result.warnings

    # --- Requests Claude would reject, which Ollama accepts ----------------
    for name in ("temperature", "top_p", "top_k"):
        if name in params:
            errors.append(
                f'`{name}`: Claude rejects it with a 400 ("Extra inputs are not '
                'permitted"). API version 2026-10-21 removed sampling parameters.'
            )
    messages = params.get("messages", [])
    if messages and messages[-1].get("role") == "assistant":
        errors.append(
            "prefill (the last message is from the assistant): Claude 4.6 and "
            "later reject it with a 400. Use structured outputs or the system "
            f"prompt. Only {', '.join(_LEGACY_CLAUDE_MODELS)} still accept it."
        )
    thinking = params.get("thinking") or {}
    if thinking.get("type") == "enabled":
        errors.append(
            '`thinking: {"type": "enabled", "budget_tokens"}`: a 400 on Claude '
            '4.7+ and every 5.x model. Use {"type": "adaptive"} and '
            "`output_config.effort`."
        )

    # --- Features Ollama silently ignores ----------------------------------
    if params.get("tool_choice"):
        errors.append("`tool_choice`: Ollama ignores every mode (auto, any, tool, none).")
    if "output_config" in params:
        errors.append(
            "`output_config` (structured output format, effort): Ollama ignores it and returns free text."
        )
    if "cache_control" in params or any(_get(b, "cache_control") for b in _blocks(params)):
        errors.append(
            "`cache_control`: Ollama has no prompt caching. (Its own KV cache can "
            "still report cache-read tokens; that is not prompt caching.)"
        )
    if params.get("metadata"):
        errors.append("`metadata`: Ollama ignores it.")
    if thinking.get("type") == "adaptive":
        errors.append('`thinking: {"type": "adaptive"}`: no effect on Ollama.')
    if "mcp_servers" in params:
        errors.append("`mcp_servers` (MCP connector): Claude API only.")
    types = {_get(b, "type") for m in messages if isinstance(m.get("content"), list) for b in m["content"]}
    if "document" in types:
        errors.append("document blocks (PDFs, citations): Ollama ignores PDFs and fails to parse citations.")

    # --- Sent, but the answer differs from Claude's -------------------------
    if params.get("stop_sequences"):
        warnings.append(
            '`stop_sequences`: Ollama stops, but reports stop_reason "end_turn" '
            'where Claude reports "stop_sequence".'
        )
    model = str(params.get("model", ""))
    if "image" in types and not re.search(r"qwen|llava|vision|gemma3", model, re.I):
        warnings.append(
            f"image blocks: {model} may be text only (llama3.2:3b returns a 400). "
            "Use the vision model, qwen3.5:4b."
        )
    if re.search(r"qwen", model, re.I) and not thinking:
        warnings.append(
            "qwen models think by default and can use up a small max_tokens "
            'before answering. Add thinking={"type": "disabled"}.'
        )
    return result
