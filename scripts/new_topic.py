"""new_topic.py — creates a new topic notebook from the template.

Run it with:  python lab.py new <name>         e.g. python lab.py new streaming
              python lab.py new <NN>-<name>    e.g. python lab.py new 03-streaming

With a bare name it takes the next free number (99 is reserved for the scratch
notebook). With a number it uses that one, which is how the topics planned in
PLAN.md §4 keep their numbers when built out of order.

It copies templates/topic.ipynb to notebooks/NN-<name>.ipynb and fills in the
number and title. The template's opening cell is full of TODO placeholders on
purpose: `python lab.py audit-comments` fails until they are replaced with a
real explanation (PLAN.md §4.2), so a topic cannot be committed half-written
without the gate noticing.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from notebook import cell_text, list_notebooks, read_notebook, to_source, write_notebook

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    match = re.fullmatch(r"(?:(\d{2})-)?([a-z0-9]+(?:-[a-z0-9]+)*)", arg)
    if not match:
        print("Usage: python lab.py new <name> | <NN>-<name>", file=sys.stderr)
        print("  name: lowercase words joined by hyphens, e.g. prompt-caching", file=sys.stderr)
        return 1
    requested, name = match.groups()

    used = {p.name[:2] for p in list_notebooks(ROOT / "notebooks")}
    number = requested or f"{max([int(n) for n in used if n != '99'] + [-1]) + 1:02d}"
    if number in used:
        print(f"Notebook number {number} is already used in notebooks/.", file=sys.stderr)
        return 1

    target = ROOT / "notebooks" / f"{number}-{name}.ipynb"
    notebook = read_notebook(ROOT / "templates" / "topic.ipynb")
    title = name.replace("-", " ").capitalize()
    for cell in notebook["cells"]:
        cell["source"] = to_source(cell_text(cell).replace("{{NN}}", number).replace("{{TITLE}}", title))
    write_notebook(target, notebook)

    print(f"Created notebooks/{target.name}\n")
    print("Next:")
    print("  1. Write the opening cell (replace every TODO). Until then")
    print("     `python lab.py audit-comments` fails, on purpose.")
    print("  2. Follow docs/authoring.md for the rest of the anatomy.")
    print("  3. Update the PLAN.md §4 table and docs/coverage.md.")
    print("  4. `python lab.py starters`, `python lab.py strip`, `python lab.py check`.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
