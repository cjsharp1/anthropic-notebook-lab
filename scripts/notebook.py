"""notebook.py — reading and writing .ipynb files, shared by the scripts.

A notebook file is JSON: a list of cells, each with a type ("markdown" or
"code"), its source, metadata (where exercise tags live) and, for code cells,
outputs. Several scripts read and write that shape (strip_outputs,
make_starters, new_topic), and they must write it exactly the way Jupyter
does, or every script run would reformat whole files and bury real changes in
diff noise. This module is the one place that knows that format.

Jupyter's own conventions, followed here:
  - `source` is stored as a list of lines, each but the last ending in "\\n"
    (a single string is also valid, and is accepted when reading)
  - the file is indented with one space, keeps non-ASCII characters as they
    are, and ends with a newline
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

Cell = dict[str, Any]
Notebook = dict[str, Any]


def read_notebook(path: Path) -> Notebook:
    """Reads and parses a notebook file."""
    data: Notebook = json.loads(path.read_text(encoding="utf-8"))
    return data


def serialize_notebook(notebook: Notebook) -> str:
    """The notebook as Jupyter writes it: one-space indent, final newline."""
    return json.dumps(notebook, indent=1, ensure_ascii=False) + "\n"


def write_notebook(path: Path, notebook: Notebook) -> None:
    """Writes a notebook in Jupyter's own format, with LF line endings."""
    path.write_text(serialize_notebook(notebook), encoding="utf-8", newline="\n")


def cell_text(cell: Cell) -> str:
    """A cell's source as one string."""
    source = cell.get("source", "")
    return "".join(source) if isinstance(source, list) else str(source)


def to_source(text: str) -> list[str]:
    """Splits text into Jupyter's list-of-lines form: "a\\nb" → ["a\\n", "b"]."""
    return text.splitlines(keepends=True)


def tags(cell: Cell) -> list[str]:
    """A cell's tags (empty when it has none)."""
    found: list[str] = cell.get("metadata", {}).get("tags", [])
    return found


def is_exercise(cell: Cell) -> bool:
    """True when the cell is an exercise (a code cell tagged `exercise`, PLAN.md §4.1)."""
    return cell.get("cell_type") == "code" and "exercise" in tags(cell)


def exercise_type(cell: Cell) -> str:
    """The exercise type tag: write (default), predict or fix (PLAN.md §4.5)."""
    for kind in ("predict", "fix"):
        if kind in tags(cell):
            return kind
    return "write"


def goal_of(markdown: Cell | None) -> str | None:
    """The goal in an exercise's markdown cell: the text after "**Goal:**" to the
    end of that line (docs/authoring.md). None when there is no goal line."""
    if not markdown or markdown.get("cell_type") != "markdown":
        return None
    match = re.search(r"\*\*Goal:\*\*\s*(.+)", cell_text(markdown))
    return match.group(1).strip() if match else None


def list_notebooks(folder: Path) -> list[Path]:
    """Every notebook in a folder (not checkpoints, not *.mine.ipynb), sorted."""
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.glob("*.ipynb") if not p.name.endswith(".mine.ipynb"))
