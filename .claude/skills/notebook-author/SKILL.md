---
name: notebook-author
description: Build or change a notebook in anthropic-notebook-lab the house way. Use when creating a topic notebook, adding or changing exercises, or editing anything under notebooks/, presets/ or labkit/.
---

# Notebook author

This repo's rules live in three guides. Do not work from memory or from
this file: read them first, every time.

1. `docs/authoring.md`: notebook anatomy, knobs, provider rules,
   exercise tagging, "Which would you choose", the commit checklist,
   kernel troubleshooting.
2. `docs/labkit.md`: what each helper renders, logs and returns.
3. `docs/presets.md`: preset format and merge rule.

Then:

- **New topic:** start from `python lab.py new <NN>-<name>` (the number from
  PLAN.md §4). Check the topic's row in PLAN.md §4 and its skills in
  `docs/coverage.md`.
- **After changing an exercise cell:** `python lab.py starters`.
- **Edit worked notebooks only.** `starters/` is generated.
- **Verify API facts** against PLAN.md §11 and the official docs before
  writing them into a notebook; anything newer than §11 gets a source URL.
- **Finish with the checklist** at the end of `docs/authoring.md`. The
  minimum gate is `python lab.py strip` then `python lab.py check` (with the
  repo's `.venv` Python). Throwaway scripts go in `.scratch/`, never a temp
  folder.
- If a rule you needed was missing from the guides, add it to
  `docs/authoring.md` in the same change.
