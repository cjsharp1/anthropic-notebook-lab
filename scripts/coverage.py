"""coverage.py — "how ready am I", as a number.

Run it with:  python lab.py coverage

Reads the skills table in docs/coverage.md (one row per CCDV-F exam skill, with
its approximate weight, the notebooks that teach it and a status) and prints
progress weighted by exam weight, per domain and overall (PLAN.md §4.3). A
skill worth 5.7% of the exam counts for more than one worth 2.7%, which a plain
checklist would hide.

Status → readiness credit (the first status phrase in the row counts):

  not started      0
  worked           1/3   the worked notebook exists
  solved           2/3   you solved it from the starter
  confident        1     you could answer exam questions on it
  study elsewhere  shown separately: no notebook covers it

Also lists what to do next: the heaviest skills with the least credit. Edit the
Status column in docs/coverage.md by hand as you study.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CREDIT = {"not started": 0.0, "worked": 1 / 3, "solved": 2 / 3, "confident": 1.0}


@dataclass
class Skill:
    id: str
    name: str
    weight: float
    notebooks: str
    status: str


def status_of(cell: str) -> str:
    """The first known status phrase in a Status cell."""
    lower = cell.lower()
    for status in [*CREDIT, "study elsewhere"]:
        if lower.startswith(status):
            return status
    return "unknown"


def parse_skills(markdown: str) -> list[Skill]:
    """The skills table: rows whose first cell is a DVF-n.n id."""
    skills = []
    for line in markdown.splitlines():
        cells = [c.strip() for c in line.split("|")]
        # "| DVF-1.1 | name | 5.7% | notebooks | exercises | status |" splits
        # into ["", id, name, weight, notebooks, exercises, status, ""].
        if len(cells) < 7 or not re.fullmatch(r"DVF-\d+\.\d+", cells[1]):
            continue
        skills.append(Skill(cells[1], re.sub(r"\s*\(.*\)$", "", cells[2]), float(cells[3].rstrip("%")),
                            cells[4], status_of(cells[6])))  # fmt: skip
    return skills


def bar(fraction: float, width: int = 20) -> str:
    filled = round(fraction * width)
    return "█" * filled + "·" * (width - filled)


def main() -> int:
    skills = parse_skills((ROOT / "docs" / "coverage.md").read_text(encoding="utf-8"))
    if not skills:
        print("No DVF-n.n rows found in docs/coverage.md.", file=sys.stderr)
        return 1
    for s in skills:
        if s.status == "unknown":
            print(f"warning: {s.id} has an unrecognized status; counted as 0", file=sys.stderr)

    def credit(s: Skill) -> float:
        return CREDIT.get(s.status, 0.0)

    total = sum(s.weight for s in skills)
    print("\nCCDV-F readiness, weighted by exam weight\n")
    for domain in dict.fromkeys(s.id.split(".")[0] for s in skills):
        rows = [s for s in skills if s.id.startswith(domain + ".")]
        weight = sum(s.weight for s in rows)
        earned = sum(s.weight * credit(s) for s in rows)
        print(
            f"  {domain.replace('DVF-', 'D')}  {bar(earned / weight)} {earned / weight:4.0%}  ({weight:.0f}% of exam)"
        )

    earned = sum(s.weight * credit(s) for s in skills)
    built = sum(s.weight for s in skills if credit(s) > 0)
    elsewhere = sum(s.weight for s in skills if s.status == "study elsewhere")
    print(f"\n  Overall readiness   {bar(earned / total)} {earned / total:4.0%}")
    print(f"  Covered by a worked notebook: {built / total:.0%} of exam weight")
    if elsewhere:
        print(f"  Study elsewhere (no notebook): {elsewhere / total:.0%} of exam weight")

    todo = [s for s in skills if s.status not in ("confident", "study elsewhere")]
    todo.sort(key=lambda s: (credit(s), -s.weight))
    if todo:
        print("\n  Next up (heaviest, least done):")
        for s in todo[:5]:
            print(f"    {s.id}  {s.weight:.1f}%  {s.status:<11}  {s.name}  [{s.notebooks}]")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
