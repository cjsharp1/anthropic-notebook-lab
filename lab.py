"""lab.py — the lab's task runner: one command for every check and tool.

Run it with the repo's virtual environment:

    .venv\\Scripts\\python lab.py <task>      (Windows)
    .venv/bin/python lab.py <task>           (macOS / Linux)

or activate the venv first and use plain `python lab.py <task>`.

Task names match the npm scripts in the other labs (check-env,
audit-comments, typecheck) so the same commands carry over. A plain Python
file rather than make or a task tool, because it runs the same on Windows and
everywhere else with nothing extra installed.

Tasks:
    check-env        what is in .env, without revealing the key
    audit-comments   every file and notebook explains itself
    typecheck        mypy over labkit/, scripts/ and this file
    lint             ruff lint, plus a format check
    format           ruff format, in place
    strip            clear notebook outputs, in place
    strip-check      fail if any notebook has outputs (the pre-commit hook)
    starters         regenerate starters/ from notebooks/
    check-starters   fail if starters/ is out of date
    new <name>       create a topic notebook from the template
    coverage         readiness weighted by exam weight
    export-questions draft trainer questions from the notebooks (exports/)
    hooks            install the pre-commit hook (once per clone)
    check            the end-of-step gate: typecheck, lint, audit,
                     strip-check, check-starters
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable
CODE = ["labkit", "scripts", "lab.py"]

TASKS: dict[str, list[list[str]]] = {
    "check-env": [[PY, "scripts/check_env.py"]],
    "audit-comments": [[PY, "scripts/audit_comments.py"]],
    "typecheck": [[PY, "-m", "mypy", *CODE]],
    "lint": [[PY, "-m", "ruff", "check", *CODE], [PY, "-m", "ruff", "format", "--check", *CODE]],
    "format": [[PY, "-m", "ruff", "format", *CODE]],
    "strip": [[PY, "scripts/strip_outputs.py"]],
    "strip-check": [[PY, "scripts/strip_outputs.py", "--check"]],
    "starters": [[PY, "scripts/make_starters.py"]],
    "check-starters": [[PY, "scripts/make_starters.py", "--check"]],
    "new": [[PY, "scripts/new_topic.py"]],
    "coverage": [[PY, "scripts/coverage.py"]],
    "export-questions": [[PY, "scripts/export_questions.py"]],
    "hooks": [["git", "config", "core.hooksPath", ".githooks"]],
}
CHECK = ["typecheck", "lint", "audit-comments", "strip-check", "check-starters"]

# Tasks print characters such as "█" and "·". On Windows, Python writes to a
# pipe in the console's legacy code page (cp1252), which cannot encode them,
# so a piped or captured run crashes. UTF-8 mode fixes that everywhere.
ENV = {**os.environ, "PYTHONUTF8": "1"}


def run_task(name: str, extra: list[str]) -> int:
    """Runs one task's commands in order, stopping at the first failure."""
    for command in TASKS[name]:
        code = subprocess.run([*command, *extra], cwd=ROOT, env=ENV).returncode
        if code != 0:
            return code
    return 0


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in [*TASKS, "check"]:
        print(__doc__)
        return 1
    name, extra = sys.argv[1], sys.argv[2:]
    if name != "check":
        return run_task(name, extra)
    for task in CHECK:
        print(f"== {task}")
        if code := run_task(task, []):
            print(f"\n`{task}` failed; the gate stops here.", file=sys.stderr)
            return code
    print("\nAll checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
