"""strip_outputs.py — clears every cell output from the lab's notebooks.

Run it with:  python lab.py strip         (clears outputs in place)
              python lab.py strip-check   (changes nothing; fails if any
                                           notebook still has outputs)

Why this exists: a notebook saves its outputs inside the .ipynb file, next to
the code. In this lab those outputs are full API requests and responses,
costs, and model text. Committing them bloats diffs with noise that changes on
every run, and one careless cell (printing a header, dumping an environment
variable) would put a secret into git history, where deleting it later does
not remove it. So the rule is: notebooks are committed with outputs cleared.
PLAN.md §2 and §8.

The pre-commit hook in .githooks/ runs the check mode, so a commit with outputs
fails instead of leaking. Install the hook once with `python lab.py hooks`.

What gets cleared, per code cell: `outputs`, `execution_count`, and the
`execution` timing metadata some editors add. Cell tags (`exercise`, `write`,
`predict`, `fix`) are kept: the starter generator depends on them.

Your working copies (*.mine.ipynb) are skipped. They are git-ignored, and their
outputs are your own work.
"""

from __future__ import annotations

import sys
from pathlib import Path

from notebook import Notebook, list_notebooks, read_notebook, write_notebook

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK_DIRS = ["notebooks", "starters", "templates"]


def strip(notebook: Notebook) -> bool:
    """Clears one notebook's outputs in memory. Returns True when anything changed."""
    changed = False
    for cell in notebook["cells"]:
        if cell.get("cell_type") != "code":
            continue
        if cell.get("outputs"):
            cell["outputs"] = []
            changed = True
        if cell.get("execution_count") is not None:
            cell["execution_count"] = None
            changed = True
        if "execution" in cell.get("metadata", {}):
            del cell["metadata"]["execution"]
            changed = True
    return changed


def main() -> int:
    check_only = "--check" in sys.argv
    paths = [p for d in NOTEBOOK_DIRS for p in list_notebooks(ROOT / d)]
    dirty: list[Path] = []
    for path in paths:
        notebook = read_notebook(path)
        if strip(notebook):
            dirty.append(path)
            if not check_only:
                write_notebook(path, notebook)

    names = [p.relative_to(ROOT).as_posix() for p in dirty]
    if not dirty:
        print(f"Checked {len(paths)} notebook(s): no outputs.")
        return 0
    if check_only:
        print(f"{len(dirty)} notebook(s) still have outputs:\n", file=sys.stderr)
        for name in names:
            print(f"  {name}", file=sys.stderr)
        print("\nRun `python lab.py strip`, then stage the notebooks again.", file=sys.stderr)
        return 1
    print(f"Stripped outputs from {len(dirty)} notebook(s):")
    for name in names:
        print(f"  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
