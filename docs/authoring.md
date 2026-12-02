# How to write a notebook

For Chris and for Claude Code. Read this, `docs/labkit.md` and
`docs/presets.md` before writing or changing a notebook.

Steps 2–4 (2026-12-02). Written from notebook 00 and revised after
building 03, 05, 06 and 08. Those four are the best examples of each
rule: 03 and 06 for both-provider notebooks, 05 for Claude-only cells in
a both-provider notebook, 08 for a Claude-only notebook.

## Anatomy, in order

| # | Cell | Purpose |
|---|---|---|
| 1 | **Opening markdown** | Four bold headings: **Concept**, **What to watch for in the output**, **Provider support**, **What the exam cares about** (name the `DVF-n.n` skills). 400+ characters; the audit checks. |
| 2 | Knobs markdown + **knobs cell** | One `const knobs = {...}` with `provider` first. The only cell a reader edits to change behavior. |
| 3 | Setup markdown + **setup cell** | `import {...} from "../labkit/mod.ts"` (including `flush`), then print `SDK_VERSION`, provider and model. The print makes a silently failed import visible. |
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

- In the knobs cell: `provider`, `maxTokens`, the model if the topic
  compares models, and any toggle the notebook's exercises flip
  (`useCache`, `confirm`).
- In a preset instead: anything longer than a line or two (system
  prompts, tool definitions, conversations). See `docs/presets.md`.
- Names are camelCase in knobs (`maxTokens`), snake_case only inside the
  request object, where the API's names are used as is.
- Safe defaults: `provider: "local"` where the topic allows it; small
  `maxTokens` (150 or less unless the topic needs more); the cheapest
  model that shows the concept (`modelFor(provider)`: Haiku 5.5 /
  llama3.2:3b).
- A spend that could surprise (batches, long contexts) needs a
  `confirm: false` knob and an estimated cost printed before the call
  (PLAN.md §6.3).

## Provider rules

- Declare support in the opening cell and in the PLAN.md §4 table:
  **both**, **Claude only**, or **both, with cells marked Claude only**.
- Mark a Claude-only cell by starting its markdown with **Claude only.**
  and saying why in a few words ("Ollama ignores `tool_choice`").
- In a both-provider notebook, a Claude-only cell checks
  `knobs.provider` and **skips with a one-line explanation** on local.
  Do not rely on labkit's guard there: its refusal is an error, and an
  error stops "Run All" at that cell. (The guard still protects the
  reader's own experiments.) Pattern: notebook 05.
- A Claude-only notebook keeps the knob but defaults it:
  `provider: "claude" as "claude" | "local", // Claude only: <why>`.
  Pattern: notebook 08.
- To show that Ollama ignores a field, send it with
  `{ allowUnsupported: true }` and say plainly that the result is about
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
| `write` (default) | the solution | `// TODO (write): <goal>` plus the `@keep` / `@starter` lines |
| `predict` | a filled-in prediction | a placeholder prediction (an `@starter` line); the next cell prints prediction vs. actual |
| `fix` | the fixed code, with a comment naming the bug | the broken code (as `@starter` lines) |

Directly above every exercise cell, a markdown cell with these two lines
(the audit and `make-starters` both check for the goal):

```markdown
**Goal:** One sentence, written as an instruction. Copied into the starter's TODO.

**Hint:** One line.
```

**What the starter keeps.** `deno task starters` rebuilds each exercise
cell from three kinds of line in the worked cell:

| Line in the worked cell | In the starter |
|---|---|
| plain code | removed (it is the answer) |
| ends with `// @keep` | kept, marker removed: signatures and variables later cells use |
| starts with `// @starter <code>` | becomes `<code>`: placeholders, and a `fix` exercise's broken code |

```ts
// @starter const prediction = "TODO: your predicted stop_reason";
const prediction = "max_tokens"; // cut off after 5 tokens
```

In the worked notebook those marker lines are just comments. Never edit
`starters/`; `deno task check-starters` (part of `deno task check`) fails
when they are out of date.

Good exercises: exam-relevant, one idea, fit in one cell, checkable from
the output.

- **A `fix` must show its symptom on every provider the cell runs on.**
  Ollama accepts requests Claude rejects (malformed tool results, prefill),
  so a bug whose only symptom is a Claude 400 looks fine locally. Either
  pick a bug with a deterministic symptom (03's dropped text, 06's
  `isDone` checked against prepared messages), or make the check cell
  Claude only (05's `withNote`).
- **A `predict` must have a stable answer.** If the answer depends on
  server state, reset it: 08 salts its cached prompt per kernel session
  so the first call is always a cache write. If it depends on model
  choices, ask about the mechanism, not the model's wording.
- **Check cells turn a stub into a visible failure**, not a crash:
  catch the API error and print it, so the starter runs to the end and
  the reader sees which exercise is unsolved (05's follow-up cell).
- **Run the generated starter too**, on each provider, before
  committing: unsolved exercises should fail visibly and nothing else
  should break. Never exercises: setup, rendering, plumbing. Keep names and
signatures stable: later cells must still run when the exercise cell is
a stub (define the variable with a placeholder, not nothing).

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
- Never commit outputs. `deno task strip` before committing; the
  pre-commit hook refuses otherwise.
- Never print or log a key, a header, or `Deno.env` wholesale.

## Checklist before commit

- [ ] Fresh kernel, run all, on every provider the notebook supports.
- [ ] Run the generated starter the same way (see "Good exercises").
- [ ] `deno task starters` regenerated, `deno task
      check-starters` passes.
- [ ] `deno task strip`.
- [ ] `deno task check` (typecheck, lint, audit, strip-check) passes.
- [ ] PLAN.md §4 table and `docs/coverage.md` updated.

## Troubleshooting the Deno kernel

- **Selecting the kernel.** One-time: `deno jupyter --install`. In VS
  Code, open the notebook → kernel picker (top right) → Jupyter Kernel →
  **Deno**. Cursor: unverified.
- **A cell prints nothing, then `ReferenceError` everywhere.** An `npm:`
  or `jsr:` import failed, and the kernel showed no error. Restart the
  kernel, run the setup cell alone, or run `deno check labkit/` in a
  terminal to see the real error. A common cause: Deno refusing a package
  published in the last 24 hours (minimum dependency age).
- **Changed a labkit file and nothing changed.** The kernel caches
  modules. Restart it.
- **Changed `.env`.** Run `resetClients()` or restart the kernel.
- **Lines printed with `console.log` go missing at the end of a cell.**
  The kernel can report the cell finished before it has sent the cell's
  console output, and the client drops what arrives late: silently, a
  different amount each run. End every cell that prints with
  `await flush();` (from labkit). `audit-comments` checks. labkit's HTML
  output is not affected.
- **A bare value at the end of a cell is echoed** even with a trailing
  semicolon. Assign it (`const totals = await session()`).
- **Working directory.** The kernel runs in the notebook's folder, so
  labkit imports are `../labkit/mod.ts`. labkit itself finds `.env`,
  `logs/` and `presets/` from its own location, so this never matters
  for them.
- **Running a notebook headless** (how steps 0–4 tested): `nbclient`
  with `kernel_name="deno"` and the notebook's folder as the working
  directory, from a Python venv outside the repo. To test the other
  provider, change the knobs cell's `provider` in memory before
  executing; never commit the switched value.
