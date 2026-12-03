"""client.py — one SDK client per provider, and the only code that touches the
API key.

Both providers use the same `anthropic.Anthropic` client class. Only two
settings differ (PLAN.md §2):

    claude  base_url https://api.anthropic.com, key from this repo's .env
    local   base_url of Ollama (default http://localhost:11434), dummy key

The trap this file exists to avoid (PLAN.md §11 D3): when `base_url` is not
set, the SDK reads ANTHROPIC_BASE_URL from the environment. Claude Code running
behind a company gateway sets exactly that variable in your shell, so an
unpinned client sends your key to the gateway instead of to Anthropic. The
Claude client here pins `base_url`, as anthropic-chat-lab's
server/anthropic.ts does. For the same reason the key is read from this repo's
.env file directly, never from the process environment.

Key rules (PLAN.md §6.1): read from .env, never printed, never logged, never
part of a rendered request. Requests carry the key in a header, which labkit
never renders; `redact_key` is a second line of defense for anything that is
rendered or logged.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import anthropic
from dotenv import dotenv_values

from .providers import CLAUDE_BASE_URL, DEFAULT_MODELS, DEFAULT_OLLAMA_BASE_URL, Provider

SDK_VERSION: str = anthropic.__version__
"""The installed SDK version, printed by every notebook's setup cell."""

REPO_ROOT: Path = Path(__file__).resolve().parent.parent
"""The repo root, found from this file rather than the working directory, so
.env, logs/ and presets/ resolve the same from notebooks/ and starters/."""

_env_cache: dict[str, str] | None = None
_clients: dict[str, anthropic.Anthropic] = {}


def _env() -> dict[str, str]:
    """The .env file, parsed once. Empty when the file does not exist."""
    global _env_cache
    if _env_cache is None:
        values = dotenv_values(REPO_ROOT / ".env")
        _env_cache = {key: value for key, value in values.items() if value is not None}
    return _env_cache


def client(provider: Provider) -> anthropic.Anthropic:
    """The SDK client for a provider, created once and cached.

    For Claude this raises a clear error when .env has no key, instead of
    letting the SDK go looking for ANTHROPIC_API_KEY in the environment.
    """
    if provider in _clients:
        return _clients[provider]
    if provider == "claude":
        api_key = _env().get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError(
                "No ANTHROPIC_API_KEY in .env. Add one (see .env.example), check it "
                "with `python lab.py check-env`, then run reset_clients() or "
                "restart the kernel."
            )
        created = anthropic.Anthropic(api_key=api_key, base_url=CLAUDE_BASE_URL)
    else:
        # Ollama ignores the key, but the SDK requires one to be set.
        created = anthropic.Anthropic(api_key="ollama", base_url=base_url_for("local"))
    _clients[provider] = created
    return created


def reset_clients() -> None:
    """Forgets cached clients and the parsed .env, so the next call re-reads it.
    Use after editing .env, instead of restarting the kernel."""
    global _env_cache
    _clients.clear()
    _env_cache = None


def base_url_for(provider: Provider) -> str:
    """Where a provider's requests go, for the rendered request header."""
    if provider == "claude":
        return CLAUDE_BASE_URL
    return _env().get("OLLAMA_BASE_URL") or DEFAULT_OLLAMA_BASE_URL


def model_for(provider: Provider, job: str = "text") -> str:
    """The default model for a provider and job ("text" or "vision"), with .env
    overrides applied for local models. In a knobs cell:

        model = model_for(knobs["provider"])
    """
    if provider == "local":
        override = _env().get("LOCAL_VISION_MODEL" if job == "vision" else "LOCAL_MODEL")
        if override:
            return override
    return DEFAULT_MODELS[provider][job]


CLAUDE_CODE_AUTH = ("inherit", "lab_key")
"""How a Claude Code child process (the Agent SDK, `claude -p`) authenticates."""


def claude_code_env(auth: str) -> dict[str, str]:
    """Environment overrides for a Claude Code child process (notebooks 14, 17).

    "inherit": no overrides. The process uses whatever your own `claude`
    uses: your login, or a gateway configured in your shell.

    "lab_key": this repo's .env key and the public API, for someone with no
    working Claude Code login. Every gateway-related variable the shell may
    carry is blanked for that process, so neither gateway credentials nor
    gateway headers travel to Anthropic, and model aliases map to public
    model IDs. The key stays in this module, as everywhere else in labkit.
    """
    if auth == "inherit":
        return {}
    if auth != "lab_key":
        raise ValueError(f"auth must be one of {CLAUDE_CODE_AUTH}, not {auth!r}")
    api_key = _env().get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("lab_key needs ANTHROPIC_API_KEY in .env (see .env.example).")
    return {
        "ANTHROPIC_API_KEY": api_key,
        "ANTHROPIC_BASE_URL": CLAUDE_BASE_URL,
        "ANTHROPIC_AUTH_TOKEN": "",
        "ANTHROPIC_CUSTOM_HEADERS": "",
        "ANTHROPIC_MODEL": "",
        "ANTHROPIC_DEFAULT_HAIKU_MODEL": "claude-haiku-5-5",
        "ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-5-5",
        "ANTHROPIC_DEFAULT_OPUS_MODEL": "claude-opus-5-5",
        "CLAUDE_CODE_USE_BEDROCK": "",
        "CLAUDE_CODE_USE_VERTEX": "",
    }


def redact_key[T](value: T) -> T:
    """Returns `value` with the API key, wherever it appears, replaced by
    "[REDACTED]". Nothing labkit renders or logs should contain the key in the
    first place; this is the second line of defense. The input is not changed.
    """
    key = _env().get("ANTHROPIC_API_KEY")
    if not key:
        return value
    text = json.dumps(value, default=str)
    if key not in text:
        return value
    redacted: Any = json.loads(text.replace(key, "[REDACTED]"))
    return redacted  # type: ignore[no-any-return]
