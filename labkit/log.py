"""log.py — appends every API call to logs/<date>.jsonl.

One JSON object per line: when, which provider and run, the request, the
response or error, the priced usage, and how long it took. The same record the
other labs keep in their activity logs (PLAN.md §1), and the source
`export-questions` reads real request/response snippets from (§4.6).

JSON Lines rather than one JSON array, because appending a line never has to
read or rewrite the file, and a half-written last line (a kernel killed
mid-call) loses one record instead of corrupting the whole file.

logs/ is git-ignored. Everything written passes through `redact_key` first,
though nothing here should contain the key anyway: the key travels in a
request header, and headers are never logged.
"""

from __future__ import annotations

import json
import warnings
from datetime import date
from typing import Any

from .client import REPO_ROOT, redact_key


def append_log(entry: dict[str, Any]) -> None:
    """Appends one entry to today's file (local date, so a day's study sits in
    one file). Never raises: a full disk or a read-only checkout must not break
    the cell that made the call, so a failure is only a warning."""
    try:
        folder = REPO_ROOT / "logs"
        folder.mkdir(exist_ok=True)
        line = json.dumps(redact_key(entry), default=str, ensure_ascii=False)
        with open(folder / f"{date.today().isoformat()}.jsonl", "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError as error:
        warnings.warn(f"labkit: could not write the call log ({error})", stacklevel=2)
