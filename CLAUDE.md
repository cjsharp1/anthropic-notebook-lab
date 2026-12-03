# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this project is

A study lab for the CCDV-F exam: one Jupyter notebook per Claude API
topic, in Python, against the real `anthropic` SDK, with every request,
response and cost rendered under the cell. People read this code to learn
from it, so **the explanation is part of the deliverable**. Readability
beats cleverness.

`PLAN.md` is the build plan and its decision log. §11 records every
verified fact with its source and date: check it before stating an API
fact, and add to it when you verify something new.

## Building or changing notebooks

Use the `notebook-author` skill (`.claude/skills/notebook-author/`). It
points to the three guides; read them first, every time:

- `docs/authoring.md`: notebook anatomy, knobs, provider rules, exercise
  tags and the `# @keep` / `# @starter` markers, the commit checklist.
- `docs/labkit.md`: what each helper renders, logs and returns.
- `docs/presets.md`: preset format and merge rule.

Edit `notebooks/` only. `starters/` is generated: run
`python lab.py starters` after changing an exercise cell.

## Conventions

- Every `.py` file opens with a module docstring that names the file and
  explains what it does, why it exists and what it teaches. Comments
  explain *why*, especially the trap; never delete a comment that
  prevents a regression. `python lab.py audit-comments` checks headers,
  notebook structure, and that every public labkit name is in
  `docs/labkit.md`.
- American English.
- Notebooks are committed with outputs cleared (`python lab.py strip`;
  the pre-commit hook refuses otherwise).

## Commands

Use the venv's Python (`.venv\Scripts\python` on Windows).

| Command | What it does |
|---|---|
| `python lab.py check` | The gate: mypy, ruff, audit, strip-check, check-starters |
| `python lab.py strip` | Clear notebook outputs |
| `python lab.py starters` | Regenerate starters |
| `python lab.py new NN-name` | New notebook from the template |
| `python lab.py check-env` | Inspect `.env` without revealing the key |
| `python lab.py coverage` | Weighted readiness from `docs/coverage.md` |
| `python lab.py export-questions` | Draft trainer questions into `exports/` |

## Rules that protect the user

- **The API key**: read only from `.env` by `labkit/client.py`; never
  print, log or render it. The Claude client pins
  `https://api.anthropic.com`; do not remove that.
- **Endpoint security**: the user's machine flags attacker-like process
  patterns. Never run scripts or interpreters from system temp folders,
  never use blanket-permission runtimes, and ask before installing new
  tools. Throwaway work goes in `.scratch/` (git-ignored); the venv is
  `.venv/`. (This is why the lab moved from Deno to Python: PLAN.md §11.)
- **Claude Code child processes** (notebooks 14, 17) inherit the user's
  own Claude Code setup by default; `labkit.claude_code_env("lab_key")`
  is the alternative. Pass model aliases (`haiku`), not raw model IDs.
- **Spend**: keep `max_tokens` small and default to the cheapest model
  that shows the concept; anything that could surprise needs a
  `"confirm": False` knob and a printed estimate.

## Testing a notebook headless

Run notebooks with `nbclient` from the venv, from the notebook's folder,
on every provider they support, worked and starter versions. Change the
`"provider"` knob in memory only; never commit the switched value. Check
starters fail only at their exercises.
