"""make_starters.py — builds starters/ from the worked notebooks/.

Run it with:  python lab.py starters         (writes starters/)
              python lab.py check-starters   (writes nothing; fails if
                                              starters/ is out of date)

Each topic ships twice (PLAN.md §4.1): the worked notebook, every cell filled
in, and a starter where the exercise cells are stubs. The reader writes the
code that matters in the starter and checks it against the worked version.
Starters are generated, never hand-edited, so the two can never drift apart:
check-starters fails when they have.

What changes in a starter:

  - Every code cell tagged `exercise` is rebuilt from three kinds of line in
    the worked cell (docs/authoring.md):
        plain lines              the answer: removed
        lines ending # @keep     kept as they are (a signature, a variable
                                 later cells use), marker removed
        lines starting
        # @starter <code>        starter only: <code> is put back
    and it opens with `# TODO (<type>): <goal>`, the goal copied from the
    "**Goal:**" line in the markdown cell above. A `fix` exercise puts its
    broken code in @starter lines; a `predict` exercise puts its placeholder
    there. Indentation before the marker is kept, so a @starter line inside a
    function stays inside it.
  - In the worked notebook the markers are left in place; they are harmless
    comments and show the author what the starter keeps.
  - The opening cell gets a note saying it is a generated starter.
  - All outputs are cleared.

Everything else (explanations, knobs, setup, demonstration cells) is copied
unchanged, so a starter runs top to bottom up to its first TODO.
"""

from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

from notebook import (
    Notebook,
    cell_text,
    exercise_type,
    goal_of,
    is_exercise,
    list_notebooks,
    read_notebook,
    serialize_notebook,
    to_source,
)

ROOT = Path(__file__).resolve().parent.parent
KEEP = re.compile(r"\s*#\s*@keep\s*$")
STARTER = re.compile(r"^(\s*)#\s*@starter ?(.*)$")


def starter_source(worked: str, kind: str, goal: str) -> str:
    """The starter version of one exercise cell's source."""
    out = [f"# TODO ({kind}): {goal}"]
    for line in worked.split("\n"):
        if match := STARTER.match(line):
            out.append(match.group(1) + match.group(2))
        elif KEEP.search(line):
            out.append(KEEP.sub("", line))
    return "\n".join(out)


def make_starter(path: Path, worked: Notebook) -> Notebook:
    """Builds a starter notebook from a worked one. Raises on authoring errors."""
    starter = copy.deepcopy(worked)
    cells = starter["cells"]
    for i, cell in enumerate(cells):
        if cell.get("cell_type") == "code":
            cell["outputs"] = []
            cell["execution_count"] = None
        if not is_exercise(cell):
            continue
        goal = goal_of(cells[i - 1] if i > 0 else None)
        if not goal:
            raise ValueError(
                f'{path.name}: exercise in cell {i + 1} has no "**Goal:**" line in the '
                "markdown cell above it (docs/authoring.md)."
            )
        cell["source"] = to_source(starter_source(cell_text(cell), exercise_type(cell), goal))

    if cells and cells[0].get("cell_type") == "markdown":
        mine = path.name.replace(".ipynb", ".mine.ipynb")
        cells[0]["source"] = to_source(
            cell_text(cells[0]) + f"\n\n> **Starter notebook**, generated from `notebooks/{path.name}` by "
            f"`python lab.py starters`. Do not edit it: save a copy as `{mine}` "
            "(git-ignored) and solve the TODO cells there. The worked notebook has the answers."
        )
    return starter


def main() -> int:
    check_only = "--check" in sys.argv
    expected = {
        ROOT / "starters" / path.name: serialize_notebook(make_starter(path, read_notebook(path)))
        for path in list_notebooks(ROOT / "notebooks")
    }
    stale = [
        p for p, content in expected.items() if not p.exists() or p.read_text(encoding="utf-8") != content
    ]
    orphans = [p for p in list_notebooks(ROOT / "starters") if p not in expected]

    if check_only:
        if not stale and not orphans:
            print(f"Checked {len(expected)} starter(s): up to date.")
            return 0
        for p in stale:
            print(f"  out of date: starters/{p.name}", file=sys.stderr)
        for p in orphans:
            print(f"  no worked notebook: starters/{p.name}", file=sys.stderr)
        print("\nRun `python lab.py starters` and commit the result.", file=sys.stderr)
        return 1

    (ROOT / "starters").mkdir(exist_ok=True)
    for p in stale:
        p.write_text(expected[p], encoding="utf-8", newline="\n")
    for p in orphans:
        p.unlink()
    print(
        f"Starters: {len(stale)} written, {len(orphans)} removed, "
        f"{len(expected) - len(stale)} already up to date."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
