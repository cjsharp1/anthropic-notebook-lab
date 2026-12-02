"""check_env.py — reports what is in your .env file, without revealing it.

Run it with:  python lab.py check-env

Carried over from anthropic-chat-lab. It reads .env and nothing else: it makes
no API call and does not contact Ollama (notebook 00 does that).

What it catches is the key you DID put in .env that the lab then refuses: a
typo in the variable name, quotes around the value, a stray space, a
placeholder, or another provider's key.

It never prints any part of the key beyond the public "sk-ant-" prefix. Never
print a secret: not to a terminal, not to a log, not to a notebook output that
might get committed.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import dotenv_values

KEY_PREFIX = "sk-ant-"
ROOT = Path(__file__).resolve().parent.parent


def key_problem(key: str) -> str | None:
    """What is wrong with the key, or None when it looks right. "Looks right" is
    all this can say: only a real API call proves a key works."""
    if key != key.strip():
        return "has spaces before or after it"
    if key[:1] in "\"'":
        return "is wrapped in quotes; remove them"
    if not key.startswith(KEY_PREFIX):
        return f'does not start with "{KEY_PREFIX}"; is it another provider\'s key?'
    if len(key) < 40:
        return "is too short to be a real key (a placeholder?)"
    return None


def main() -> int:
    print("Checking .env...\n")
    env_path = ROOT / ".env"
    if not env_path.exists():
        print("FAIL  No .env file.", file=sys.stderr)
        print("      Copy the template:  Copy-Item .env.example .env", file=sys.stderr)
        print("      (macOS / Linux:     cp .env.example .env)", file=sys.stderr)
        return 1
    # Parsed here rather than loaded into os.environ, so the check sees exactly
    # what the file says, not a value that leaked in from the shell.
    env = {k: v for k, v in dotenv_values(env_path).items() if v is not None}

    failed = False
    key = env.get("ANTHROPIC_API_KEY", "")
    if not key:
        # Not a failure: the local provider needs no key.
        print("none  ANTHROPIC_API_KEY is empty.")
        print("      Local (Ollama) cells work without it. To run Claude")
        print("      cells, paste a key after ANTHROPIC_API_KEY= in .env.")
        print("      Get one at https://console.anthropic.com/settings/keys")
    elif problem := key_problem(key):
        print(f"FAIL  ANTHROPIC_API_KEY {problem}", file=sys.stderr)
        failed = True
    else:
        # Length is safe to show; it says nothing about the secret part.
        print(f"PASS  ANTHROPIC_API_KEY looks well-formed ({KEY_PREFIX}..., {len(key)} characters)")

    # Local settings have defaults in labkit, so missing ones are a note.
    for name in ("OLLAMA_BASE_URL", "LOCAL_MODEL", "LOCAL_VISION_MODEL"):
        value = env.get(name)
        print(f"PASS  {name} = {value}" if value else f"none  {name} not set; labkit uses its default")

    # The trap from PLAN.md §11 D3. labkit pins the Claude base URL, so this is
    # harmless here, but any other code using the SDK without a pinned
    # base_url would send the key to this address.
    if os.environ.get("ANTHROPIC_BASE_URL"):
        print("\nnote  Your shell sets ANTHROPIC_BASE_URL (Claude Code")
        print("      behind a gateway does this). labkit ignores it and")
        print("      always calls https://api.anthropic.com.")

    print("\n.env needs fixing." if failed else "\n.env looks good.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
