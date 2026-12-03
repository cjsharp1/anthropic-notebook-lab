# How to write a notebook

For Chris and for Claude Code. Read this, `docs/labkit.md` and
`docs/presets.md` before writing or changing a notebook.

Steps 2–4, revised for Python (2026-12-02). Written from notebook 00 and
revised after building 03, 05, 06 and 08. Those four are the best examples
of each rule: 03 and 06 for both-provider notebooks, 05 for Claude-only
cells in a both-provider notebook, 08 for a Claude-only notebook.

All commands below run with the repo's venv: `.venv\Scripts\python lab.py
<task>` on Windows, `.venv/bin/python lab.py <task>` elsewhere (or activate
the venv and use `python`).

## Anatomy, in order

| # | Cell | Purpose |
|---|---|---|
| 1 | **Opening markdown** | Four bold headings: **Concept**, **What to watch for in the output**, **Provider support**, **What the exam cares about** (name the `DVF-n.n` skills). 400+ characters; the audit checks. |
| 2 | Knobs markdown + **knobs cell** | One `knobs = {...}` dict with `"provider"` first. The only cell a reader edits to change behavior. |
| 3 | Setup markdown + **setup cell** | `sys.path.insert(0, "..")` (labkit lives in the repo root, one folder up), `from labkit import ...`, then print `SDK_VERSION`, provider and model. |
| 4 | **Raw SDK cell** | The topic's call once with `client(provider)` and no labkit helper, so the reader sees what the helper wraps. |
| 5 | **Helper cells** | The same and further calls through `call` / `stream` / `run`. |
| 6 | **Exercise cells** | 2–5 per notebook, tagged (below). |
| 7 | **Which would you choose** | 3–6 decisions (below). |
| 8 | **Try this** | 2–3 open-ended variations. |

Every code cell has a markdown cell directly above it saying, in a line
or two, what it demonstrates. The audit checks this too.

Annotated example: `notebooks/00-setup.ipynb`. Read it cell by cell
alongside this table.

## Knobs

- In the knobs dict: `"provider"`, `"max_tokens"`, the model if the topic
  compares models, and any toggle the notebook's exercises flip
  (`"use_cache"`, `"confirm"`). Read them as `knobs["max_tokens"]`.
- In a preset instead: anything longer than a line or two (system
  prompts, tool definitions, conversations). See `docs/presets.md`.
- Keys are snake_case, matching the API's own field names, so a knob and
  the request field it feeds read the same.
- Safe defaults: `"provider": "local"` where the topic allows it; small
  `"max_tokens"` (150 or less unless the topic needs more; Haiku 5.5's
  adaptive thinking shares the budget, so leave room); the cheapest model
  that shows the concept (`model_for(provider)`: Haiku 5.5 / llama3.2:3b).
- A spend that could surprise (batches, long contexts) needs a
  `"confirm": False` knob and an estimated cost printed before the call
  (PLAN.md §6.3).
- End a cell whose last line is a value you do not want echoed with an
  assignment (`totals = session()`): Jupyter shows the value of a cell's
  last expression.

## Provider rules

- Declare support in the opening cell and in the PLAN.md §4 table:
  **both**, **Claude only**, or **both, with cells marked Claude only**.
- Mark a Claude-only cell by starting its markdown with **Claude only.**
  and saying why in a few words ("Ollama ignores `tool_choice`").
- In a both-provider notebook, a Claude-only cell checks
  `knobs["provider"]` and **skips with a one-line explanation** on local.
  Do not rely on labkit's guard there: its refusal is an exception, and an
  exception stops "Run All" at that cell. (The guard still protects the
  reader's own experiments.) Pattern: notebook 05.
- A Claude-only notebook keeps the knob but defaults it:
  `"provider": "claude",  # Claude only: <why>`. Pattern: notebook 08.
- To show that Ollama ignores a field, send it with
  `allow_unsupported=True` and say plainly that the result is about
  Ollama, not the API.
- Add a "run it on both" comparison where behavior differs by model
  (tool selection, argument quality, when a loop stops), and say that
  the local model's failures are about the model, not the API.
- Anything exam-relevant must be confirmed on Claude, never on local
  output alone.

## Exercises

Tag a cell in its metadata: `"tags": ["exercise", "<type>"]`. In VS Code:
the cell's `...` menu → Add Cell Tag.

| Type | The worked notebook shows | The starter shows |
|---|---|---|
| `write` (default) | the solution | `# TODO (write): <goal>` plus the `@keep` / `@starter` lines |
| `predict` | a filled-in prediction | a placeholder prediction (an `@starter` line); the next cell prints prediction vs. actual |
| `fix` | the fixed code, with a comment naming the bug | the broken code (as `@starter` lines) |

Directly above every exercise cell, a markdown cell with these two lines
(the audit and `make_starters` both check for the goal):

```markdown
**Goal:** One sentence, written as an instruction. Copied into the starter's TODO.

**Hint:** One line.
```

**What the starter keeps.** `python lab.py starters` rebuilds each
exercise cell from three kinds of line in the worked cell:

| Line in the worked cell | In the starter |
|---|---|
| plain code | removed (it is the answer) |
| ends with `# @keep` | kept, marker removed: signatures, docstrings, variables later cells use |
| starts with `# @starter <code>` | becomes `<code>`, at the marker's indentation: placeholders, and a `fix` exercise's broken code |

```python
def collect(events) -> dict:  # @keep
    """Builds the reply from stream events."""  # @keep
    ...the answer...
    # @starter return {"text": "", "stop_reason": None, "output_tokens": 0}
```

Keep a `# @keep` docstring (or another kept statement) in every kept
function, so the starter's stub is still valid Python. In the worked
notebook the marker lines are just comments. Never edit `starters/`;
`python lab.py check-starters` (part of `python lab.py check`) fails when
they are out of date.

Good exercises: exam-relevant, one idea, fit in one cell, checkable from
the output.

- **A `fix` must show its symptom on every provider the cell runs on.**
  Ollama accepts requests Claude rejects (malformed tool results, prefill),
  so a bug whose only symptom is a Claude 400 looks fine locally. Either
  pick a bug with a deterministic symptom (03's dropped text, 06's
  `is_done` checked against prepared messages), or make the check cell
  Claude only (05's `with_note`).
- **A `predict` must have a stable answer.** If the answer depends on
  server state, reset it: 08 salts its cached prompt per kernel session
  so the first call is always a cache write. If it depends on model
  choices, ask about the mechanism, not the model's wording.
- **Check cells turn a stub into a visible failure**, not a crash:
  catch the API error and print it, so the starter runs to the end and
  the reader sees which exercise is unsolved (05's follow-up cell).
- **Run the generated starter too**, on each provider, before
  committing: unsolved exercises should fail visibly and nothing else
  should break.

Never exercises: setup, rendering, plumbing. Keep names and signatures
stable: later cells must still run when the exercise cell is a stub
(define the variable with a placeholder, not nothing).

Aim per notebook: at least one `predict` and one `fix` (notebook 00, as
setup, has only a `predict`).

## Which would you choose

The exam asks for the best option in a scenario. Each decision is
written as:

1. **The situation**, as a question with the options in it.
2. **Pick:** the answer.
3. **Tiebreaker:** the principle that decides it, named exactly as in the
   Anthropic Certification Trainer (`docs/TIEBREAKERS.md`,
   `src/data/data-tiebreakers.js`), because exported questions must name
   one of these (PLAN.md §4.6). The ones this lab uses most:
   - *Root cause*: fix the fault where it starts, not where it shows up.
   - *The mechanism's own contract*: rely on the documented signal
     (`stop_reason`, the error type), not on how the output looks.
   - *Match the tool to the requirement*: e.g. batch vs. synchronous,
     `tool_choice` `any` vs. a named tool.
   - *Retry only what can succeed*: 429/529 yes, 400 never.
   - *Signal beats volume*, *Guaranteed beats likely*, *Built-in feature
     over workaround*, *Smallest thing that works*, *Pin what must not
     drift*, *Bound what cannot be guaranteed to converge*, *Keep
     untrusted content apart from instructions*, *Enforce at the layer
     the adversary cannot edit*, *Measured beats intuitive*, *The option
     that meets every stated goal*.
4. **Demonstrated:** the cell that shows it.
5. **Docs:** the official page that backs it (platform.claude.com or
   code.claude.com).

## Coverage

When a notebook adds or changes exercises, update its rows in
`docs/coverage.md`: exercise IDs (`NN-<type>-<short-name>`, e.g.
`03-fix-chunked`) and status.

## Writing style

- Explain why, and especially the trap (the thing that silently goes
  wrong). Carried over from the other labs.
- American English. Plain words; short sentences.
- Never commit outputs. `python lab.py strip` before committing; the
  pre-commit hook refuses otherwise.
- Never print or log a key, a header, or `os.environ` wholesale.

## Checklist before commit

- [ ] Fresh kernel, run all, on every provider the notebook supports.
- [ ] Run the generated starter the same way (see "Good exercises").
- [ ] `python lab.py starters` regenerated; `check-starters` passes.
- [ ] `python lab.py strip`.
- [ ] `python lab.py check` (typecheck, lint, audit, strip-check,
      check-starters) passes.
- [ ] PLAN.md §4 table and `docs/coverage.md` updated.

## Troubleshooting the kernel

- **Setting up.** Once per clone: `uv venv .venv`, then
  `uv pip sync requirements.txt --python .venv` (or `python -m venv .venv`
  and `pip install --no-binary claude-agent-sdk -r requirements.txt`: the
  Agent SDK is installed from source so it uses the `claude` already on
  your PATH instead of bundling its own; `uv` reads that rule from
  `pyproject.toml`). VS Code finds `.venv` and offers
  it as the notebook's kernel; pick it in the kernel picker (top right).
- **`ModuleNotFoundError: labkit`.** The setup cell's
  `sys.path.insert(0, "..")` did not run, or the notebook is not one
  folder below the repo root. Run the setup cell.
- **Changed a labkit file and nothing changed.** Python caches imported
  modules. Restart the kernel.
- **Changed `.env`.** Run `reset_clients()` or restart the kernel.
- **Working directory.** VS Code runs a notebook in its own folder, hence
  `".."` in the setup cell. labkit itself finds `.env`, `logs/` and
  `presets/` from its own location, so this never matters for them.
- **Running a notebook headless** (how steps 0–4 tested): `nbclient` from
  the venv, with the notebook's folder as the working directory. To test
  the other provider, change the knobs cell's `"provider"` in memory
  before executing; never commit the switched value. Throwaway test
  scripts go in `.scratch/` (git-ignored) inside the repo, never in a
  temp folder.
