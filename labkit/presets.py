"""presets.py — `load_preset(name, **overrides)`: a request shape from a JSON file.

Small changes go in a notebook's knobs cell. Larger request shapes (a long
system prompt, a set of tool definitions, a multi-turn conversation) live in
presets/<name>.json, so that changing behavior means swapping a file, not
editing code (PLAN.md §2).

Merge rule, kept deliberately simple so it never surprises (documented in
docs/presets.md):

  - start from the preset file
  - drop keys starting with "$" ("$comment", "$claudeOnly"): notes for the
    reader, not request fields
  - overrides win, key by key, at the top level only
  - lists (`messages`, `tools`, `stop_sequences`) are REPLACED, never
    concatenated: an override of `tools` is the full tool list

The result must have `model`, `max_tokens` and `messages`; anything less
raises here, with the preset's name, instead of as a 400 later.
"""

from __future__ import annotations

import json
from typing import Any

from .client import REPO_ROOT


def read_preset(name: str) -> dict[str, Any]:
    """Reads presets/<name>.json as is, notes included."""
    path = REPO_ROOT / "presets" / f"{name}.json"
    try:
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise FileNotFoundError(f'No preset "{name}" (looked for presets/{name}.json)') from None
    except json.JSONDecodeError as error:
        raise ValueError(f"presets/{name}.json is not valid JSON: {error}") from None
    return data


def load_preset(name: str, **overrides: Any) -> dict[str, Any]:
    """Loads a preset and merges keyword overrides over it. Returns request
    params ready for `call`, `stream` or `client.messages.create(**params)`."""
    merged = {key: value for key, value in read_preset(name).items() if not key.startswith("$")}
    merged.update(overrides)
    missing = [key for key in ("model", "max_tokens", "messages") if key not in merged]
    if missing:
        raise ValueError(
            f'Preset "{name}" plus overrides is missing {", ".join(missing)}. '
            f'Pass them as overrides, e.g. load_preset("{name}", model=model, max_tokens=300).'
        )
    return merged
