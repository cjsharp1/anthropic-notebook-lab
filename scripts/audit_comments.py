"""audit_comments.py — checks that every source file and notebook explains itself.

Run it with:  python lab.py audit-comments

Carried over from anthropic-chat-lab and extended to notebooks. The rules
(PLAN.md §8) are easy to state and impossible to verify by memory across
dozens of files, so this walks the tree and checks. It is deliberately crude:
it can tell a present explanation from an absent one, not a good one from a
bad one. What it catches is the file written in a hurry that never got its
explanation, which is the realistic failure.

Three checks:

  1. Python files (labkit/, scripts/, lab.py) open with a module docstring
     that names the file and is long enough to be an overview rather than a
     label.
  2. Worked notebooks (notebooks/) open with a markdown cell of real length
     that no longer holds the template's TODO placeholders; every code cell
     has a markdown cell directly above it saying what it demonstrates; and
     every exercise has a "**Goal:**" line in that markdown. starters/ are
     generated from notebooks/ and templates/ are unfinished by design, so
     neither is audited.
  3. Every public function, class or constant in labkit/ is named in
     docs/labkit.md, so the helper reference cannot silently fall behind the
     code (PLAN.md §5.1).
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

from notebook import Cell, cell_text, goal_of, is_exercise, list_notebooks, read_notebook

ROOT = Path(__file__).resolve().parent.parent

MIN_HEADER_CHARS = 120
"""Minimum prose in a module docstring. Below this you get a label
("utils.py — utilities"), not an overview. Same value as chat-lab."""

MIN_INTRO_CHARS = 400
"""Minimum length of a notebook's opening cell: it has to cover the concept,
what to watch for, provider support and what the exam cares about."""


def audit_header(path: Path) -> str | None:
    """Checks one Python file's module docstring. Returns the problem, or None."""
    docstring = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8")))
    if not docstring:
        return "no module docstring before the first line of code"
    if path.name not in docstring:
        return f'docstring does not name the file ("{path.name}")'
    prose = " ".join(docstring.split())
    if len(prose) < MIN_HEADER_CHARS:
        return f"docstring is {len(prose)} chars: a label, not an overview"
    return None


def audit_notebook(cells: list[Cell]) -> list[str]:
    """Checks one notebook. Returns every problem found (cell numbers 1-based,
    as an editor shows them)."""
    problems: list[str] = []
    first = cells[0] if cells else None
    if not first or first.get("cell_type") != "markdown":
        problems.append("does not open with a markdown cell")
    else:
        intro = cell_text(first).strip()
        if len(intro) < MIN_INTRO_CHARS:
            problems.append(
                f"opening cell is {len(intro)} chars (needs {MIN_INTRO_CHARS}+: concept, "
                "what to watch for, provider support, what the exam cares about)"
            )
        if re.search(r"\bTODO\b", intro):
            problems.append("opening cell still has the template's TODO placeholders")

    for i, cell in enumerate(cells):
        if cell.get("cell_type") != "code":
            continue
        above = cells[i - 1] if i > 0 else None
        if not above or above.get("cell_type") != "markdown" or not cell_text(above).strip():
            problems.append(f"code cell {i + 1} has no markdown cell above it")
        elif is_exercise(cell) and not goal_of(above):
            # make_starters copies this goal into the starter's TODO line and
            # fails without it; catching it here names the cell earlier.
            problems.append(f'exercise in cell {i + 1} has no "**Goal:**" line in the markdown above it')
    return problems


def public_names(path: Path) -> list[str]:
    """Top-level public names in a module: functions, classes, and assigned
    constants or aliases not starting with an underscore."""
    names: list[str] = []
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.append(node.name)
        elif isinstance(node, ast.Assign):
            names += [t.id for t in node.targets if isinstance(t, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.append(node.target.id)
    return [n for n in names if not n.startswith("_")]


def main() -> int:
    misses: list[tuple[str, str]] = []
    sources = (
        sorted((ROOT / "labkit").glob("*.py")) + sorted((ROOT / "scripts").glob("*.py")) + [ROOT / "lab.py"]
    )
    for path in sources:
        if problem := audit_header(path):
            misses.append((path.relative_to(ROOT).as_posix(), problem))

    notebooks = list_notebooks(ROOT / "notebooks")
    for path in notebooks:
        for problem in audit_notebook(read_notebook(path)["cells"]):
            misses.append((path.relative_to(ROOT).as_posix(), problem))

    reference_path = ROOT / "docs" / "labkit.md"
    reference = reference_path.read_text(encoding="utf-8") if reference_path.exists() else ""
    if not reference:
        misses.append(("docs/labkit.md", "missing"))
    for path in sorted((ROOT / "labkit").glob("*.py")):
        if path.name == "__init__.py":
            continue
        for name in public_names(path):
            # Backticked, so a name that appears in prose does not count.
            if reference and f"`{name}" not in reference:
                misses.append((f"labkit/{path.name}", f"`{name}` is not documented in docs/labkit.md"))

    print(f"\nChecked {len(sources)} Python file(s) and {len(notebooks)} notebook(s).\n")
    if not misses:
        print("Every file and notebook explains itself.\n")
        return 0
    print(f"{len(misses)} problem(s):\n")
    for where, problem in misses:
        print(f"  {where}\n    {problem}\n")
    return 1


if __name__ == "__main__":
    sys.exit(main())
