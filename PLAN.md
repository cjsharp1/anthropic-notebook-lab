# anthropic-notebook-lab — build plan

A hands-on lab for the Claude Certified Developer – Foundations (CCDV-F)
exam: the Messages API worked through as code, one notebook per topic,
with every request, response, token count and cost rendered right under
the cell that caused it.

Status: **built (2026-12-03): steps 0–8 complete.** The lab moved from
Deno/TypeScript to Python at the end of step 4 (§11, "Move to Python").
All 19 notebooks (00–17 and 99) have starters; the step 8 full pass ran
every worked notebook on each provider it supports and every starter, in
fresh kernels, with 0 errors in worked notebooks. `export-questions`
drafts trainer items into `exports/` for hand review. The first export
was reviewed and its 98 keepers merged into the trainer (2026-12-04, §11),
and GitHub Pages serves `index.html`. What remains is Chris's: studying.

Conventions in this document:

- "Carried over" marks a convention taken from `anthropic-chat-lab` or
  `local-rag-lab`. Read those repos before starting; where this plan and
  those repos disagree on style, the repos win.
- **verify** marks a fact that has not been checked against current
  docs. Step 0 checks it, and the plan is corrected where it was wrong.

---

## 1. Goals and non-goals

### What the lab is for

`anthropic-chat-lab` already lets the reader change models, tools,
system prompt, caching, thinking and effort without touching source,
and watch the raw JSON. What it hides is the code: the reader turns a
dropdown, the server writes the request. CCDV-F tests the developer who
writes that request, handles that stream, and closes that tool loop.

This lab is the other half. The reader writes (or edits) small,
self-contained cells against the real SDK, runs them, and sees exactly
what went over the wire. Changing behavior means editing a short
"knobs" cell or a JSON preset and re-running, never digging through an
app's source.

### Seeing behind the scenes

Every API call made through the lab's helpers renders, inline under the
cell:

- the request as sent (collapsible JSON tree), with the API key never
  shown
- the response (collapsible JSON tree), with `stop_reason` and `usage`
  pulled out as a summary line
- tokens in / out / cache write / cache read, and cost in dollars
- for multi-call runs (tool loops, agents, batches), a numbered timeline
  of every call in the run

Every call is also appended to a git-ignored `logs/<date>.jsonl`, for
parity with the other labs' activity logs.

### Audience

Chris, studying for CCDV-F over the next 2–3 weeks. Self-learning, not
teaching material, but written so a colleague could clone it and follow
along.

### Non-goals (first version)

- No web UI, no custom notebook front end, no cell runner. Jupyter is
  the front end.
- No hosting. Runs locally only.
- No TypeScript or Deno. The lab was planned in TypeScript to match the
  other labs, and moved to Python in step 4 (§2, §11 "Move to Python").
- No Claude Code automation beyond what the exam tests. Notebook 17
  drives Claude Code headless (`claude -p`) to teach D3 (8%); building
  Claude Code workflows or plugins for their own sake stays out. The
  Claude Agent SDK is in scope (notebook 14).
- No duplication of `anthropic-chat-lab`'s orchestration patterns or
  `anthropic-mcp-lab`'s server work; notebooks link to those repos where
  the topic is better shown there.

---

## 2. Design choices worth knowing

**Jupyter, not a custom app.** A notebook already provides the UX
wanted: editable cells, run-one-at-a-time, state kept between cells,
outputs saved next to the code. Building that from scratch means a
code editor, a sandboxed execution backend and state management, which
is a bigger project than the learning it serves.

**Python and the standard Jupyter kernel.** The lab was built on
Deno's TypeScript kernel through step 4, then moved to Python (§11, "Move
to Python"): Deno running with full permissions is a malware pattern that
endpoint security flags, and its kernel cannot be restricted. The
standard Python kernel (`ipykernel`) is everyday developer tooling, VS
Code supports it fully, IPython updates a display in place
(`display(..., display_id=True)` then `handle.update(...)`), and it
delivers all printed output (the Deno kernel dropped late lines). The
`anthropic` Python SDK covers everything the notebooks use.

Environment: a repo-local `.venv` (git-ignored) with exact pins in
`requirements.txt`, compiled from `requirements.in` by
`uv pip compile --exclude-newer <date>`: a cutoff date that refuses
freshly published versions, the same supply-chain guard Deno applied by
default. Throwaway scripts live in `.scratch/` inside the repo, never in
a temp folder.

Tasks run through `lab.py` (`python lab.py <task>`), keeping the other
labs' task *names* (`check-env`, `audit-comments`, `typecheck`) so muscle
memory carries over.

**Two providers, one SDK.** Ollama (v0.14.0+) serves a subset of the
Messages API at `/v1/messages`, so the same `anthropic` SDK client
talks to either Claude or a local model by changing `baseURL` (and a
dummy key for Ollama). `provider: "claude" | "local"` is a knob in every
notebook. Local runs are free reps; Claude runs are where the
Claude-specific features and behavior are learned.

What Ollama does not support (probed on 0.40.19, see §11 D7): the
`count_tokens` and Batches endpoints (404), citations (400). Worse, it
**silently accepts and ignores** `tool_choice` (all modes),
`output_config.format`, `output_config.effort`, `cache_control`,
`metadata`, PDF document blocks and `temperature`, and it **accepts**
prefill and `thinking.budget_tokens`, which current Claude models reject
with 400. It reports `cache_read_input_tokens` from its own KV prefix
cache with no `cache_control` at all, and reports `end_turn` where
Claude reports `stop_sequence`. Its token counts are approximate, from
the local model's tokenizer.

Rules that follow from this:

- Each notebook declares its provider support in its first markdown
  cell and in the §4 table: **both**, **Claude only**, or **both, with
  cells marked Claude only**.
- `labkit` refuses, with a clear message, to send a Claude-only feature
  to the local provider (a guard keyed on the request's fields), rather
  than trusting Ollama to error. Step 0 confirmed most of these are
  silent no-ops on Ollama, so the guard is required, not optional.
- The guard also runs **Claude's rules on every provider**: a request
  Claude would reject (sampling parameters, prefill, `budget_tokens`
  thinking on 4.7+/5.x) is refused locally too, with Claude's error
  message, so a local rep never "works" in a way Claude would not.
- On the local provider, the inspector labels token counts
  "approximate", labels any cache-read count "Ollama KV cache, not
  prompt caching", and shows cost as $0.00 (local), never a Claude
  price.
- Local default model: `llama3.2:3b` for text and tools (no thinking,
  so `max_tokens` is not eaten); `qwen3.5:4b` for vision (it thinks by
  default and exhausts small `max_tokens`; send
  `thinking: {type: "disabled"}` to it).
- Behavior comparisons (tool selection, argument quality, when the loop
  stops) are a feature, not a bug: notebooks 05 and 06 include a
  "run it on both" exercise and say plainly that the local model's
  failures are about the model, not the API.

**Knobs cell + presets, not source edits.** Every notebook opens with
one cell holding a plain config object (model, max_tokens, system
prompt, tools on/off, etc.). Larger request shapes live in
`presets/*.json` and load with one call. Changing behavior = edit the
knobs or swap a preset, re-run.

**Helpers are thin and readable.** `labkit/` wraps the SDK only to
observe it, never to hide it. Each notebook shows the raw SDK call at
least once before switching to the helper, so the reader knows what the
helper is doing.

**Outputs are stripped before commit.** Notebook outputs can contain
response text, costs and (by accident) secrets. A strip task runs before
every commit (§8).

---

## 3. Architecture

### 3.1 Folder layout

```
anthropic-notebook-lab/
├── README.md               # carried over: what you need, setup, tour
├── CLAUDE.md               # carried over: conventions for Claude Code
├── PLAN.md                 # this file, kept as the build's record
├── LICENSE                 # MIT
├── index.html              # carried over: GitHub Pages one-page overview
├── lab.py                  # task runner: python lab.py <task>
├── requirements.in         # direct dependencies
├── requirements.txt        # exact pins, generated by uv with a date cutoff
├── pyproject.toml          # ruff and mypy settings
├── .env.example            # ANTHROPIC_API_KEY=, OLLAMA_BASE_URL=, LOCAL_MODEL=
├── .gitignore              # .env, logs/, exports/, .ipynb_checkpoints/, *.mine.ipynb
├── labkit/
│   ├── __init__.py         # the notebook API: from labkit import call, stream, ...
│   ├── client.py           # SDK client per provider (Claude or Ollama base_url); key never printed
│   ├── providers.py        # provider config + the Claude-only feature guard
│   ├── render.py           # request/response → HTML JSON tree + summary line
│   ├── usage.py            # tokens → dollars (pricing table, see §6.2)
│   ├── trace.py            # call, run (a with block), session; renders the timeline
│   ├── stream.py           # collects stream events; renders event list
│   ├── presets.py          # load_preset("name", **overrides) → request params
│   └── log.py              # append each call to logs/<date>.jsonl
├── presets/                # JSON request shapes used by the notebooks
├── data/                   # small fixtures: images, a PDF, sample docs
├── notebooks/              # worked notebooks, see §4
├── starters/               # same notebooks with exercise cells blanked, see §4.1
├── templates/
│   └── topic.ipynb         # skeleton used by `python lab.py new`
├── scripts/
│   ├── notebook.py         # .ipynb read/write shared by the scripts
│   ├── check_env.py        # carried over: inspects .env only
│   ├── audit_comments.py   # carried over, extended to notebooks (§8)
│   ├── strip_outputs.py    # clears outputs from every .ipynb
│   ├── make_starters.py    # notebooks/ → starters/ (§4.1)
│   ├── new_topic.py        # `python lab.py new <name>` (§4.2)
│   ├── coverage.py         # `python lab.py coverage` (§4.3)
│   └── export_questions.py # notebooks → trainer questions (§4.6)
├── .claude/
│   └── skills/
│       └── notebook-author/SKILL.md   # §5.1: points Claude Code at the guides
└── docs/
    ├── how-it-works.html   # carried over: the reader's tour
    ├── coverage.md         # §4.3: exam domains → notebooks → status
    ├── authoring.md        # §5.1: how to write a notebook
    ├── labkit.md           # §5.1: helper reference
    └── presets.md          # §5.1: preset file format
```

### 3.2 One cell, end to end

1. Reader edits the knobs cell and runs a cell that calls
   `call(params, provider=...)` from `labkit/trace.py`.
2. `call` records the request, sends it through the SDK client, records
   the response or error.
3. `render.py` renders request, response and the usage/cost summary as
   HTML under the cell.
4. `log.py` appends one JSON line.
5. The function returns the SDK's own `Message` object unchanged, so
   the reader's code works with real SDK types.

---

## 4. Notebooks

Reconciled in step 0 against the official CCDV-F exam guide v1.1
(effective 2026-12-07, §11 D1). Domain tags (D1–D8) refer to the guide's
domains; `docs/coverage.md` maps every guide skill to these notebooks.
Each notebook ends with 2–3 "try this" exercises and a short "what the
exam cares about" note.

The guide is broader than the Messages API: Claude Code (8%) and
Security (8%) are whole domains, and prompt/context engineering is 15%.
Notebooks 15, 16 and 17 were added for that (§11 Q1).

| # | Notebook | Covers | Domains | Provider |
|---|---|---|---|---|
| 00 | setup | check-env from a cell, first call, reading a `Message`, why `baseURL` is pinned | D2 | both |
| 01 | messages-basics | roles, system prompt (and the mid-conversation `system` role on 5.x), multi-turn (state lives in the client), `max_tokens`, all 7 `stop_reason` values | D2 | both; `stop_sequence`/`refusal`/`pause_turn` cells Claude only |
| 02 | model-options | tiers, context windows, cost per tier, tokens; non-determinism; why `temperature`/`top_p`/`top_k` now return 400 (API version 2026-10-21) and prefill returns 400 on 4.6+, and what replaced them | D5, D2 | both; the 400 demos are Claude only |
| 03 | streaming | event types in order, accumulating text, final message, terminal-event bugs, stream errors mid-flight | D2 | both (identical event sequence verified) |
| 04 | structured-output | `output_config.format` with JSON schema, `strict: true` tools, `messages.parse()` with Pydantic, defensive parsing, schema limits | D6, D2 | Claude only for `output_config` (Ollama ignores it); both for parse-and-validate |
| 05 | tool-use | tool design and descriptions, `tool_use` → `tool_result`, `tool_choice` modes, parallel calls, `is_error`, minimal responses, who executes | D8, D2 | both; `tool_choice` cells Claude only |
| 06 | agent-loop | a hand-written loop: iteration cap, stop conditions, the run timeline; diagnosing a missing pattern from a trace | D1 | both (compare) |
| 07 | vision-documents-files | images, PDFs, citations and "not found" answers, Files API ingestion | D2, D6 | images both (`qwen3.5:4b`); PDFs, citations, Files Claude only |
| 08 | prompt-caching | `cache_control` placement, single/layered/rolling breakpoints, minimums (512–4,096 by model), 5m vs 1h TTL, automatic caching, write vs read in `usage`, quantifying savings | D5 | Claude only |
| 09 | thinking-and-effort | adaptive thinking, `display`, `output_config.effort` levels; why `budget_tokens` returns 400 on 5.x | D5 | Claude only |
| 10 | tokens-and-batches | `countTokens`, Message Batches: create, poll, results, 50% discount; realtime vs batch | D5, D2 | Claude only |
| 11 | errors-and-retries | error classes (400/401/429/529/timeout), SDK `maxRetries`/`timeout`, what the SDK already retries, what never to retry | D2 | Claude only |
| 12 | mcp | MCP connector (`mcp_servers` + `mcp_toolset`, beta); client-side MCP; built-in vs custom tools vs Skills vs MCP; links to anthropic-mcp-lab | D8 | Claude only for the connector |
| 13 | evals | golden set, code grader, LLM-as-judge calibrated against hand labels, comparing prompts and model versions | D4, D5 | both (compare) |
| 14 | agent-sdk | `@anthropic-ai/claude-agent-sdk` `query()`, hooks for deterministic actions, subagents, vs. the loop in 06; self-hosted vs Managed Agents | D1, D7 | Claude only |
| 15 | context-engineering | prompt revision, system vs user placement, few-shot, compaction, tool-output pruning, when to start fresh | D6 | both |
| 16 | security | prompt injection with layered defenses, hooks/least privilege, key handling (server-side proxy); links to local-prompt-injection-lab | D7 | both |
| 17 | claude-code-headless | `claude -p` from cells with `--output-format json` / `stream-json`; CLAUDE.md hierarchy and precedence shown with throwaway project dirs; `settings.json` and permission modes (`--permission-mode`, `--allowedTools`); a hook that blocks a command; choosing among Skill, plugin, rules file, hook, subagent, slash command | D3, D2, D7 | Claude Code only (uses the reader's Claude Code login, not `ANTHROPIC_API_KEY`) |
| 99 | scratch | blank knobs cell + every preset, for free play | — | both |

Notebook 17 notes:

- Every run happens in a fresh throwaway directory the cell creates, with
  its own `CLAUDE.md` and `.claude/settings.json`, so it never reads or
  edits this repo or the reader's real config. It must sit outside the
  repo (or the repo's own `CLAUDE.md` would join the hierarchy) and,
  given the endpoint security alerts (§11 "Move to Python"), not in a
  system temp folder. Decided at build time: `~/anthropic-notebook-lab-sandbox/`,
  deleted by the notebook's last cell. The cell prints the directory
  tree before each run so the precedence lesson is visible.
- It runs the CLI through `subprocess`, and `labkit` renders the JSON
  result (`result`, `total_cost_usd`, `num_turns`, `session_id`) and the
  `stream-json` events with the same inspector as API calls.
- Claude Code reads the shell's own auth and base URL, unlike the
  Claude provider; the notebook explains that difference.
- Default to read-only tools and `--max-turns` 3; any cell that lets
  Claude Code write files does so only inside its temp directory.
- **Verify** at the start of the build: the installed CLI's current flags
  (`--output-format`, `--permission-mode`, `--max-turns`, `--settings`,
  `--setting-sources`) and its JSON result shape.

Every notebook also ends with a **"Which would you choose"** section
(§4.4) and includes the exercise types in §4.5.

### 4.1 Worked notebooks and starters

Each topic ships twice:

- `notebooks/NN-name.ipynb`: the worked version, every cell filled in
  and run-tested. The reference answer.
- `starters/NN-name.ipynb`: the same notebook with exercise cells
  replaced by a `// TODO` stub. Explanation cells, the knobs cell,
  imports and setup cells stay intact, so the starter runs top to bottom
  up to the first TODO.

The point is that the reader writes the code that matters (the stream
handler, the `tool_result` loop, the cache placement), not just reads
it. Worked notebooks are for checking, not for starting.

How starters are made:

- In the worked notebook, each cell the reader should write is tagged
  `exercise` in its cell metadata, and has a markdown cell above it
  stating the goal and a one-line hint.
- `scripts/make_starters.py` copies every notebook to `starters/`,
  replaces each `exercise`-tagged cell's source with
  `# TODO: <goal from the cell above>` plus the lines marked `# @keep` /
  `# @starter` (docs/authoring.md), and clears outputs.
- Starters are generated, never hand-edited. `python lab.py starters`
  regenerates them; `python lab.py check-starters` fails if `starters/` is
  out of date with `notebooks/`.
- Each notebook tags 2–5 exercise cells, chosen for exam relevance.
  Setup, rendering and plumbing are never exercises.

Working copies: the reader solves exercises in a copy
(`starters/NN-name.mine.ipynb`, git-ignored via `*.mine.ipynb`), so
regenerating starters never overwrites their work.

### 4.2 New topics (`python lab.py new <name>`)

`scripts/new_topic.py` copies `templates/topic.ipynb` to
`notebooks/NN-<name>.ipynb` with the next free number. The template
holds:

- the opening markdown cell with headings to fill in (concept, what to
  watch for in the output, provider support, what the exam cares about)
- the knobs cell, including `provider`
- the `labkit` imports
- one example `exercise`-tagged cell with its goal/hint markdown cell
- the closing "try this" section

A new topic passes `audit-comments` once its opening cell is written.

### 4.3 Coverage map (`docs/coverage.md`)

Built in step 0 from the **official** CCDV-F exam guide, before any
notebook: one row per exam domain / skill, with its weight, the
notebook(s) and exercise IDs that cover it, and a status column
(not started / worked / solved from starter / confident).

- Drives build and study order: highest-weight, least-covered rows
  first.
- Shows gaps honestly: any row with no notebook is either given one or
  marked "study elsewhere" with a link (docs, course module).
- `python lab.py coverage` prints the table with weighted progress, so
  "how ready am I" is a number, not a feeling.

### 4.4 "Which would you choose" sections

The exam (if it follows CCAR-F) asks for the best option in a scenario,
not for code. Each notebook closes with 3–6 decisions the topic
teaches, written as: the situation, the options, the pick, and the
tiebreaker that decides it (least work, root cause, signal vs. noise,
what the question explicitly asks). Examples: streaming vs. not;
`tool_choice` `auto` vs. `any` vs. a named tool; caching vs. batching to
cut cost; which errors to retry. Each decision links to the cell that
demonstrates it and to the official doc that backs it.

### 4.5 Exercise types

Exercises (tagged `exercise`, §4.1) carry a second tag for their type:

- `write`: fill in the code (default).
- `predict`: before a cell runs, a short cell asks for a prediction
  (`stop_reason`, cache-read tokens, loop iterations, which tool is
  called). The next cell runs and prints prediction vs. actual. Works in
  both worked notebooks and starters.
- `fix`: a deliberately broken cell to diagnose from its trace. Starter
  shows the broken code; worked notebook shows the fix and names the
  bug. Examples: missing `tool_result`, content changed ahead of a cache
  breakpoint, retrying a 400, a stream handler that drops the final
  text.

Aim per notebook: at least one `predict` and one `fix`.

### 4.6 Export to the Certification Trainer

`scripts/export_questions.py` (`python lab.py export-questions`) turns
finished notebooks into scenario questions for Chris's **Anthropic
Certification Trainer** repo, tagged to the CCDV-F exam:

- Sources: each "Which would you choose" decision, and each `fix`
  exercise with its real request/response snippet from `logs/` (key
  redacted).
- Output: a JS data file in the trainer's **Exam Simulation** format
  (`SIM_QUESTIONS.push(...)`, shape documented in the trainer's
  `src/data/data-sim-questions-dvp.js:15-40`): `exam: "CCDV-F"`,
  `domains` (`v1`–`v8`, mapped from D1–D8 via the trainer's
  `data-exams.js`), `objectives` (`DVF-n.n`), plain-text `stem`,
  `exhibit: {lang, title, body}` for code and trace snippets (rendered
  in `<pre><code>` as text, so no escaping), `options[{key, text,
  explanation}]`, `correct`, `tiebreaker` (must exist in the trainer's
  `data-tiebreakers.js`), `rationale`, non-empty `sources`, `volatile`,
  `contentDate`. No trainer change is needed: the exhibit field already
  displays snippets. Questions must still pass the trainer's
  `npm run check` after import.
- Generated questions are drafts: written to `exports/` (git-ignored),
  reviewed by hand before they go into the trainer.

---

## 5. The helpers (`labkit/`)

- `call(params, opts?)` — one non-streaming call, inspected and logged.
- `stream(params, opts?)` — streaming call; renders text as it arrives
  if the kernel supports updating a display (**verify**), otherwise
  renders the full event list when done.
- `run(name, fn)` — groups every `call`/`stream` inside `fn` into one
  timeline with a total cost.
- `loadPreset(name)` — reads `presets/<name>.json`, merges the knobs
  over it, returns typed params.
- `show(obj)` — the JSON tree renderer, usable on anything.
- A running session total (calls, tokens, dollars) printed by any
  helper on request: `session()`.

All helpers return SDK types untouched. No helper changes a request
silently; any default it applies is shown in the rendered request.

---

### 5.1 Authoring documentation

`docs/how-it-works.html` explains the lab to a reader. These docs
explain how to *build* notebooks, for Chris and for Claude Code. They
are written in step 2 as drafts and finished in step 3, after the first
real notebooks show what the rules actually need to say. Markdown, not
HTML: they are working references read in the editor and by agents.

**`docs/authoring.md`: how to write a notebook**

- Anatomy, in order: opening markdown cell (concept, what to watch for,
  provider support, what the exam cares about), knobs cell, setup cell,
  raw-SDK cell (the call once without helpers), helper cells, exercise
  cells, "try this" section.
- One annotated example notebook, cell by cell, with why each cell is
  there.
- Knobs: which settings belong in the knobs cell vs. a preset; naming;
  safe defaults (small `max_tokens`, cheapest model that shows the
  concept).
- Provider rules: how to declare support, how to mark a Claude-only
  cell, when to add a "run it on both" comparison.
- Exercises: how to tag a cell `exercise` and its type (`write`,
  `predict`, `fix`, §4.5); the goal/hint markdown
  format; what makes a good exercise (exam-relevant, one idea, fits in
  one cell, checkable against the output); what is never an exercise
  (setup, rendering, plumbing); keeping signatures stable so later
  cells still run in the starter.
- "Which would you choose" sections: format, tiebreaker vocabulary,
  linking to the demonstrating cell and the official doc.
- Updating `docs/coverage.md` when a notebook adds or changes exercises.
- Writing style: explain why and the trap, carried over from the other
  labs; American English; no output committed.
- Checklist before commit: fresh-kernel run on each supported provider,
  starters regenerated and checked, outputs stripped, `audit-comments`
  and `typecheck` pass, the §4 table updated.
- Troubleshooting the kernel: the venv, selecting it in VS Code,
  restarting after a `labkit` change, headless runs.

**`docs/labkit.md`: helper reference**

Every exported `labkit` function: signature, what it renders, what it
logs, what it returns, provider behavior, one short example. Kept in
step with the code: `audit-comments` is extended to fail if an exported
`labkit` function is missing from `labkit.md`.

**`docs/presets.md`: preset file format**

The JSON shape of a preset, how knobs merge over it (which wins, how
arrays like `tools` merge), naming, and an annotated example. Notes
which preset fields are Claude-only so the provider guard and the doc
agree.

**`.claude/skills/notebook-author/SKILL.md`**

A short skill so Claude Code builds notebooks the same way every time,
whether creating a topic or adding exercises. It does not repeat the
guides: it tells Claude Code to read `docs/authoring.md`,
`docs/labkit.md` and `docs/presets.md` first, start from
`python lab.py new`, and finish with the authoring checklist. `CLAUDE.md`
points to the skill and the guides.

---

## 6. API key, models, cost

### 6.1 API key

Carried over rules from `anthropic-chat-lab`'s CLAUDE.md, adapted:
read from a git-ignored `.env` (only needed for the Claude provider), never printed, never written to logs or
outputs, redacted in any rendered request. `check-env` reports only
whether a key is present and well-formed.

### 6.2 Models and pricing

One table in `labkit/usage.py` (model ID → price per million tokens for
input, output, 5m cache write, 1h cache write, cache read; batch is a
flat 50% off). Reuse `anthropic-chat-lab`'s `server/models.ts` and
`server/usage.ts` as the starting point, with the prices in §11 D4
(checked 2026-12-02; Haiku 5.5 has a price tier above 100K prompt
tokens). Stamp the table with that date. Default model in knobs cells:
`claude-haiku-5-5` (cheapest; 512-token cache minimum, so caching demos
stay small).

### 6.3 Spend guard

Default `max_tokens` kept small in every knobs cell. The batches
notebook prints an estimated cost and requires the reader to flip a
`confirm = true` knob before submitting.

---

## 7. Build order

0. **Verify facts (§10).** No code until done. Build
   `docs/coverage.md` from the official exam guide and reorder §4 and
   this build order by exam weight if they disagree. Correct this plan.
1. Repo skeleton: tasks and pinned dependencies, `.env.example`, `.gitignore`, LICENSE,
   `check-env`, `strip-outputs`, `audit-comments`.
2. All of `labkit/` (`client`, `providers`, `render`, `usage`, `log`,
   `trace`, `stream`, `presets`); prove it in notebook 00 on both
   providers. Draft `docs/authoring.md`, `docs/labkit.md`,
   `docs/presets.md` and the notebook-author skill.
3. Tooling: the template, `new-topic`, `make-starters`,
   `check-starters`, `coverage`.
4. **Minimum useful lab.** Notebooks 03 (streaming), 05 (tool use),
   06 (agent loop) and 08 (prompt caching), built by following the
   drafts, each with starters, "Which would you choose" and at least one
   `predict` and one `fix`. Finish the authoring docs with what building
   these taught. **Chris starts studying here** while the rest is built.
   Step 0 kept these four: they cover the three heaviest domains (D2
   20%, D1 17%, D5 12%) plus D8.
5. Remaining notebooks in coverage-map order: 04, 15, 11, 14, 17, 13,
   09, 01, 02, 07, 10, 12, 16, 99 (weight of the domains each serves, then
   how much the exam's skills lean on it). Every notebook is built from the docs; any rule the docs
   lack is added to them in the same step.
6. `export-questions`; first export reviewed by hand.
7. Reader docs: README, CLAUDE.md (pointing to the skill and guides),
   `docs/how-it-works.html`, `index.html`.
8. Full pass: run every worked notebook top to bottom from a fresh
   kernel on each provider it supports, record total Claude cost,
   regenerate and run every starter to its first TODO, strip outputs,
   run all checks. Re-read the authoring docs against the finished
   notebooks and fix any drift.

Each step ends with `python lab.py strip` and `python lab.py check`
(typecheck, lint, audit-comments, strip-check, check-starters).

---

## 8. Conventions (carried over)

- Every `.py` file opens with a module docstring naming the file and
  explaining what it does, why it exists and which concept it teaches.
- Comments explain *why*, and especially the trap. Never delete a
  comment that prevents a regression.
- Every notebook opens with a markdown cell explaining the concept and
  what to watch for in the output, and each code cell has a one-line
  markdown cell above it saying what it demonstrates.
- `audit-comments` enforces both: module docstrings, and a first markdown
  cell of meaningful length in every notebook.
- Notebooks are committed with outputs cleared: run `python lab.py strip`
  before every commit.
- Edit worked notebooks only; starters are regenerated from them. When
  an exercise cell changes, run `python lab.py starters` in the same commit.
- Readability beats cleverness. This repo is read to learn from.
- American English throughout.

---

## 9. Risks

- **Endpoint security alerts.** Tooling that looks like an attacker's
  (a script runtime with blanket permissions, scripts run from temp
  folders) gets flagged. Mitigation: standard Python tooling, a repo-local
  venv and `.scratch/`, no temp-folder execution (§11 "Move to Python").
- **Stale API facts.** Feature names and prices move. Mitigation:
  every **verify** item checked against official docs, with the date
  recorded.
- **Secrets in outputs.** Mitigation: redaction in `labkit/client.py`, strip
  task before commit, `.env` git-ignored.
- **Local model teaches the wrong lesson.** A weak local model's tool
  use or instruction following can look like API behavior. Mitigation:
  Claude-only guard, provider labels on every output, and anything
  exam-relevant confirmed on Claude.
- **Building eats the study time.** Mitigation: the step 4 milestone;
  study from it while the rest is built, and cut late notebooks before
  cutting study days.
- **Scope creep into an app.** Mitigation: §1 non-goals. A UI is a
  future-work item, not v1.

---

## 10. Facts to verify before building (step 0)

All ten checked on 2026-12-02; answers and sources are in §11 (D1–D8).
The **verify** markers left in earlier sections are resolved there.

1. `deno jupyter` installs and runs in VS Code and Cursor on Windows
   (and other platforms Chris uses).
2. `npm:@anthropic-ai/sdk` imports and streams inside the kernel,
   against both Claude and Ollama.
3. `Deno.jupyter.html` / display updates behave as §5 assumes.
4. The official CCDV-F exam guide's domains and weights; adjust §4.
5. Current model IDs and prices.
6. Current status and parameter names for: prefill, structured
   outputs, citations, extended thinking, effort, MCP from the API.
7. Prompt caching minimums per model.
8. Ollama's Messages API support on the installed version: which
   fields it rejects vs. silently ignores, whether streaming event
   types and `stop_reason` values match Claude's, tool-use support of
   the installed local models, vision support.
9. The Anthropic Certification Trainer's question schema, and whether
   it can display code/trace snippets (§4.6).
10. The TypeScript Claude Agent SDK package name and current API
    (re-verified for the Python package `claude-agent-sdk` while building
    notebook 14; see §11 step 5)
    (notebook 14).

Record each answer with its source URL and date in §11.

---

## 11. Decisions

(Filled in during the build. Each entry: date, decision, why.)

**Read the entries in order.** Steps 0–4 were built on Deno and
TypeScript; entries that mention `deno.json`, `.ts` files, `flush()` or
the Deno kernel describe that period and are kept as the record. The
lab moved to Python at the end of step 4: see "Move to Python" below,
which supersedes them where they conflict.

### Step 0 findings (2026-12-02)

**D1. Exam guide (§10.4).** Official source: CCDV-F Exam Guide v1.1,
effective 2026-12-07, linked from
https://anthropic-partners.skilljar.com/page/partner-certifications.
70 items (60 scored), scenario multiple choice with "select N", 120
minutes, pass at scaled 720/1000. Domains: D1 Agents and Workflows 17%,
D2 Applications and Integration 20%, D3 Claude Code 8%, D4 Eval,
Testing and Debugging 10%, D5 Model Selection and Optimization 12%, D6
Prompt and Context Engineering 15%, D7 Security and Safety 8%, D8 Tools
and MCP 10%. 24 skills in total; mapped in `docs/coverage.md`. The
trainer repo's `data-exams.js` matches v1.1. Decision: added notebooks
15 and 16, renamed 02 and 07, reordered the build (§4, §7).

**D2. Deno kernel (§10.1–3).** Deno 2.9.8 installed via winget;
`deno jupyter --install` registered the kernelspec. Verified headlessly
with nbclient: `npm:@anthropic-ai/sdk@1.15.0` imports; `Deno.jupyter.html`
renders; `broadcast("display_data", …, transient.display_id)` followed
by `broadcast("update_display_data", …)` replaces the display in place,
so `stream()` can render text live. Streaming works against Claude and
Ollama. Decision: no Python fallback needed. Not verified: Cursor.

**D3. Environment traps.**
- Deno's minimum dependency age (24h default) blocked SDK 1.16.0
  (published 2026-12-01). Decision: keep the policy, pin
  `@anthropic-ai/sdk@1.15.0` in `deno.json`, bump deliberately.
- A failed `npm:` import in a cell produced no error output.
  Decision: the setup cell imports `labkit` and prints the SDK version,
  so a failed import is visible; documented in `docs/authoring.md`
  troubleshooting.
- A shell-level `ANTHROPIC_BASE_URL` (as set for Claude Code behind a
  gateway) is picked up by the SDK when `baseURL` is unset and the call
  fails with the gateway's 401. Decision: `labkit/client.ts` pins
  `baseURL: "https://api.anthropic.com"`, carried over from
  `anthropic-chat-lab/server/anthropic.ts`, and notebook 00 explains it.

**D4. Models and prices (§10.5).** Sources:
https://platform.claude.com/docs/en/about-claude/models/overview and
https://platform.claude.com/docs/en/about-claude/pricing. USD per MTok,
input / 5m write / 1h write / cache read / output:
Fable 5.2 8/10/16/0.20/40; Opus 5.5 4/5/8/0.20/20; Opus 5, 4.8, 4.7,
4.6 5/6.25/10/0.50/25; Sonnet 5.5 2/2.50/4/0.10/10; Sonnet 5
2/2.50/4/0.20/10; Sonnet 4.6 3/3.75/6/0.30/15; Haiku 5.5 (≤100K prompt)
0.10/0.125/0.20/0.01/0.50, (>100K) 0.50/0.625/1/0.05/2.50; Haiku 4.5
1/1.25/2/0.10/5. Batch: 50% off. Sonnet 4.5 retired 2026-11-30; Opus 4.5
retires 2027-01-22. Live check: `claude-haiku-5-5` streams and returns
`usage` with `cache_creation` split by TTL and
`output_tokens_details.thinking_tokens`.

**D5. Feature status (§10.6, §10.7).** Live-checked on
`claude-haiku-5-5` where marked (live).
- API version: SDK 1.15.0 sends `anthropic-version: 2026-10-21` (live).
  That version removes `temperature`, `top_p`, `top_k`: 400 "Extra
  inputs are not permitted" (live).
  https://platform.claude.com/docs/en/api/versioning
- Prefill: 400 on 4.6+ (live). Replaced by structured outputs or the
  system prompt.
  https://platform.claude.com/docs/en/build-with-claude/working-with-messages
- Structured outputs: GA, `output_config.format: {type: "json_schema",
  schema}`, `strict: true` on tools, TS `messages.parse()` with
  `zodOutputFormat()`. Requires `additionalProperties: false`; no
  numeric/length constraints, recursion or `oneOf`; not combinable with
  citations.
  https://platform.claude.com/docs/en/build-with-claude/structured-outputs
- Citations: `citations: {enabled: true}` on every document block; text,
  PDF and custom content; `char_location` / `page_location` /
  `content_block_location`.
  https://platform.claude.com/docs/en/build-with-claude/citations
- Thinking: `{type: "adaptive"}` is the default on 4.6+ and 5.x;
  `{type: "enabled", budget_tokens}` is a 400 on 4.7+/5.x (live);
  `display` defaults to omitted on 5.x.
  https://platform.claude.com/docs/en/build-with-claude/extended-thinking
- Effort: GA, `output_config.effort` = low | medium | high | xhigh |
  max; default high (medium on Opus 5.5 and Haiku 5.5).
  https://platform.claude.com/docs/en/build-with-claude/effort
- MCP connector: beta, header `mcp-client-2026-09-15`,
  `mcp_servers: [{type: "url", url, name, authorization_token?}]` plus
  `tools: [{type: "mcp_toolset", mcp_server_name}]` via
  `client.beta.messages`.
  https://platform.claude.com/docs/en/agents-and-tools/mcp-connector
- Prompt caching: minimum 512 tokens (5.x Fable, Opus 5.5, Opus 5,
  Sonnet 5.5, Haiku 5.5), 1,024 (Opus 4.8, Sonnet 5, Sonnet 4.6), 2,048
  (Opus 4.7), 4,096 (Opus 4.6, Haiku 4.5); up to 4 breakpoints;
  `ttl: "1h"` option; automatic caching via top-level `cache_control`.
  https://platform.claude.com/docs/en/build-with-claude/prompt-caching
- Stop reasons: `end_turn`, `max_tokens`, `stop_sequence` (live),
  `tool_use`, `pause_turn`, `refusal`, `model_context_window_exceeded`.
  https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons
- Token counting: free `messages.countTokens()`. Batches: up to 100,000
  requests or 256 MB, 24h expiry, results kept 29 days.
- SDK retries: `maxRetries` 2, `timeout` 600,000 ms; retries connection
  errors, 408, 409, 429, 5xx; honors `x-should-retry` and `retry-after`.

**D6. Agent SDK (§10.10).** `@anthropic-ai/claude-agent-sdk` (0.3.334
published 2026-12-01; pin 0.3.333 for the age policy). Entry point
`query({prompt, options})` returns an async generator of `SDKMessage`;
also `tool()`, `createSdkMcpServer()`, hooks, subagents. It bundles a
Claude Code binary. Its use inside a Deno kernel is unverified: spike
it at the start of notebook 14.
https://code.claude.com/docs/en/agent-sdk/typescript

**D7. Ollama 0.40.19 (§10.8).** Probed with `qwen3.5:4b` and
`llama3.2:3b` at `/v1/messages`:

| Field / feature | Ollama behavior |
|---|---|
| streaming events | identical sequence to Claude, except `message_start` omits `stop_reason` (Claude sends `null`); found building notebook 03 |
| tools (auto) | works on both models |
| `tool_choice` any / tool / none | silently ignored |
| `stop_sequences` | stops, but reports `end_turn` (llama); qwen's thinking ignored it |
| image blocks | `qwen3.5:4b` correct; `llama3.2:3b` 400 (not multimodal) |
| `metadata`, `cache_control`, `effort`, `temperature` | silently ignored |
| `output_config.format` | silently ignored (free text returned) |
| PDF document block | silently ignored (model says no content) |
| citations | 400 (request fails to parse) |
| `thinking` adaptive / enabled / disabled | adaptive no effect; disabled works; budget accepted |
| prefill | accepted (Claude: 400) |
| `count_tokens`, batches endpoints | 404 |
| `usage.cache_read_input_tokens` | non-zero from Ollama's KV prefix cache |

`qwen3.5:4b` thinks by default and used up `max_tokens: 200` without
text. Decision: the guard and labels in §2; `llama3.2:3b` is the local
default.

**D8. Trainer schema (§10.9).** CCDV-F already exists in the trainer
(domains `v1`–`v8`, skills `DVF-n.n`). The Simulation bank's `exhibit`
field already renders code as plain text. Decision: export to that
format (§4.6); no trainer issue needed.

### Step 1 decisions (2026-12-02)

- **Narrow permissions per task.** Each `deno.json` task grants only
  what it needs (`check-env`: read `.env`, one env var; `strip`: write
  to the notebook folders only). Why: Deno's permission model enforces
  the "inspects .env only" rule that chat-lab could only promise.
- **Pre-commit hook in `.githooks/`**, installed with `deno task hooks`
  (`core.hooksPath`). It runs `strip-check` and fails; it never rewrites
  files mid-commit. Why: §8 says strip before every commit, and a rule
  enforced by memory is the one that leaks a secret.
- **`deno task check`** runs typecheck, lint + fmt check, audit and
  strip-check: the end-of-step gate in §7 as one command. `lint` was
  added to the gate (not in the original plan) because it is free and
  caught an unused parameter on its first run.
- **`audit-comments` covers all three rules now**: `.ts` headers,
  notebook opening cell (400+ chars, no template TODOs) plus a markdown
  cell above every code cell, and labkit exports named in
  `docs/labkit.md`. Only `notebooks/` is audited: starters are
  generated, templates are unfinished by design.
- **`check-env` prints no part of the key** beyond the public `sk-ant-`
  prefix (chat-lab showed 8 characters), and notes a shell-level
  `ANTHROPIC_BASE_URL` (§11 D3).
- **`deno.lock` is committed**, so a clone resolves the exact same
  package contents.

### Step 2 decisions (2026-12-02)

- **`labkit/mod.ts`** added (not in §3.1): the single import for
  notebooks, Deno's convention for a folder entry point. It also
  re-exports the SDK, so notebooks never repeat the pinned version.
- **`provider` is a required option on every `call`/`stream`**, not
  module state set once. Why: every cell then says where it went, and
  the knobs cell stays the single source (`{ provider: knobs.provider }`).
- **The guard runs only on the local provider.** On Claude, the API's
  own 400 is the lesson and labkit shows it as it arrives. On local, it
  refuses both Ollama no-ops and requests Claude would reject (§2).
  `allowUnsupported: true` sends anyway, for demonstrations.
- **Unknown models are "unpriced", not $0.00 and not a fallback
  price.** chat-lab fell back to Opus rates; a made-up number is worse
  for learning than an honest gap.
- **Costs below a cent show six decimals** (`$0.000009`): a Haiku call
  is millionths of a dollar, and chat-lab's four decimals show $0.0000.
- **Outside the kernel, labkit prints plain text** instead of HTML, so
  it can be exercised from a script. Trap found: reading `Deno.jupyter`
  outside the kernel throws rather than returning undefined.
- **Deno kernel echoes a trailing expression even with a semicolon.**
  Cells assign results they do not want echoed.
- **Tiebreakers use the trainer's names** (`data-tiebreakers.js`), not
  the ad hoc vocabulary in §4.4, so exported questions need no mapping.
  §4.4's examples ("least work", "signal vs. noise") are superseded.
- **Notebooks are authored with a scratch nbformat script** outside
  the repo, until step 3's template and `new-topic` exist; the committed
  `.ipynb` is the source of truth and is edited normally from then on.

### Step 3 decisions (2026-12-02)

- **Starter markers.** §4.1 said starters keep "any function signature
  the rest of the notebook depends on" without saying how a script finds
  it. Decision: per-line markers in the worked cell. `// @keep` lines
  stay; `// @starter <code>` lines appear only in the starter; other
  lines are the answer and are dropped. One rule covers all three
  exercise types: a `fix` cell keeps its broken code in `@starter`
  lines, a `predict` cell its placeholder. Why: explicit and visible in
  the worked cell, no parsing of TypeScript.
- **Goal format.** The markdown above an exercise has `**Goal:**` and
  `**Hint:**` lines. The goal becomes the starter's
  `// TODO (<type>): <goal>`. Both `audit-comments` and `make-starters`
  enforce it.
- **Starters are committed**, and `check-starters` is part of
  `deno task check`, so a changed exercise without regenerated starters
  fails the gate (§8).
- **`deno task new` takes `NN-name` or `name`.** The planned topics have
  fixed numbers (§4) and are built out of order, so "next free number"
  alone would misnumber them.
- **Coverage credit:** not started 0, worked 1/3, solved 2/3,
  confident 1, weighted by each skill's share of its domain's weight.
  "Study elsewhere" rows are reported separately.
- **`scripts/notebook.ts`** holds the .ipynb read/write format shared
  by the scripts (Jupyter's one-space indent, list-of-lines sources), so
  regenerating never reformats a file.

### Step 4 decisions so far (2026-12-02)

- **Fix exercises must not depend on API validation.** Ollama accepts
  malformed tool conversations that Claude rejects, so a `fix` whose
  symptom is a Claude 400 would "pass" locally. Notebooks that support
  both providers use bugs with deterministic symptoms (03: dropped text;
  06: `isDone` checked against prepared messages).
- **Kernel race: console output at the end of a cell can be lost.** The
  Deno kernel can report a cell finished before sending its stdout, and
  the client drops late lines. First misdiagnosed as "cells ending in a
  comment" from a 4-line test; running notebook 06 on Claude disproved
  it. Measured with nbclient: 30 lines printed, 5 to 13 delivered; with
  a trailing wait of 100 ms, all delivered in every run (up to 400 lines
  of 200 characters; 20 ms was not enough at that volume). Decision:
  labkit `flush(ms = 100)`, every printing cell ends with
  `await flush();`, enforced by `audit-comments`. Not verified whether VS
  Code also drops the late lines; the fix is harmless either way.
- **Ollama differences found while building:** `message_start` omits
  `stop_reason` (D7 table); its token counts hide the per-iteration
  input growth of an agent loop, so notebook 06 says to watch that on
  Claude.

- **Claude-only cells skip instead of erroring** in both-provider
  notebooks, because an error stops "Run All" (authoring guide).
- **Claude facts checked live while building 05 and 08**
  (`claude-haiku-5-5`, 2026-12-02): `tool_choice` `any` / named force a
  call with no thinking block; `none` can return empty content; text
  before `tool_result` blocks and a missing result are 400s ("`tool_use`
  ids were found without `tool_result` blocks immediately after"), text
  after them is fine, and results split over two consecutive user
  messages are accepted (merged). Caching: a 3,300-token system prompt
  writes once then reads; a 350-token one (below 512) silently never
  caches; a one-character change before the breakpoint rewrites the
  whole prefix; `ttl: "1h"` is reported in
  `usage.cache_creation.ephemeral_1h_input_tokens`; top-level automatic
  caching moves the breakpoint forward each turn.
- **Ollama's `tool_choice: any` "works" with llama3.2** only because
  that model calls a tool whenever one is offered; `none` is the mode
  that shows Ollama ignoring the parameter, so notebook 05 demonstrates
  that one.
- **Step 4 spend on Claude:** $0.0050 across 55 calls logged through
  labkit (every notebook and starter run, Haiku 5.5). Raw-SDK cells and
  the fact-checking probes are not logged; estimated at a few tenths of
  a cent more.

### Questions answered (2026-12-02)

- **Q1. Claude Code (D3, 8%).** Decision: add notebook 17
  (`claude-code-headless`, §4), driving `claude -p` from cells in
  throwaway temp directories. §1's non-goal narrowed to match. Why: D3
  is 8% of the exam and nothing else in the lab covers it. Installed
  CLI at decision time: Claude Code 2.1.334.
- **Q2. Key for the Claude provider.** Decision: this lab gets its own
  `.env` (created from `.env.example`, git-ignored), and Chris adds a
  key by hand. Nothing reads `anthropic-chat-lab/.env` any more. Why:
  the lab's spend shows separately, and no repo depends on another
  repo's secrets.

### Step 5 decisions and facts (2026-12-02)

- **Notebook 04 (structured output), facts checked live on Haiku 5.5:**
  a schema without `"additionalProperties": false` is a 400 ("must be
  explicitly set to false"); `minimum`/`maximum` are a 400 ("not
  supported"); with `max_tokens` 8 the reply stops at `max_tokens` with
  cut-off JSON; a plain "reply with JSON only" prompt came back inside a
  code fence; citations plus `output_config.format` is a 400. The Python
  SDK's `messages.parse(output_format=Model)` moves unsupported Pydantic
  constraints into the field description and validates afterwards, so a
  rule like `rating` 1–5 is requested, not enforced: validate in code.
- **Notebook 15 (context engineering), facts checked live:** context
  editing (`context-management-2025-06-27`, `clear_tool_uses_20250919`
  with `trigger` 5,000 and `keep` 2) cleared 4 of 6 results, 16,015
  tokens, and reports them in `context_management.applied_edits`.
  Compaction on demand (`compact-2026-09-04`, top-level
  `compaction={"type": "summarize"}`) returns one `compaction` block with
  `stop_reason: "compaction"`, top-level usage 0 and the real cost in
  `usage.iterations`; continuing with the block first cut the next turn
  from about 25,000 to under 1,000 input tokens. A history starting on an
  orphan `tool_result` is a 400; starting on an assistant turn is
  accepted. Sources:
  https://platform.claude.com/docs/en/build-with-claude/context-editing,
  https://platform.claude.com/docs/en/build-with-claude/compaction-on-demand
- **Notebook 11 (errors and retries):** the Python SDK retries 408, 409,
  429, 5xx, timeouts and connection errors (`max_retries` 2, backoff 0.5 s
  doubling to 8 s with jitter), honors `retry-after(-ms)` and
  `x-should-retry`; 529 is `OverloadedError`, a subclass of
  `InternalServerError`. A mid-stream `error` event surfaces as
  `APIStatusError` with status 200, so retry decisions must also read the
  error type. SDK 2.x no longer accepts `temperature` at all (a
  `TypeError` before sending); `extra_body` still sends it, and Claude
  answers 400. Real error responses (401, 404, 400) checked live; retry
  timing measured against `labkit/fake_api.py`, a new loopback server
  that plays scripted responses (documented in docs/labkit.md).
- **Notebook 14 (Agent SDK), decisions with Chris:** the Python package
  `claude-agent-sdk` (0.2.189) is installed **from source**
  (`[tool.uv.pip] no-binary` in `pyproject.toml`): its wheels bundle a
  ~178 MB Claude Code executable that would run from `.venv`, while the
  source package uses the `claude` already on PATH. Credentials default
  to **inherit** (the child process uses whatever the user's `claude`
  uses: Chris's company gateway); a `"lab_key"` knob value, built by
  `labkit.claude_code_env`, uses the `.env` key against the public API
  with every gateway variable blanked, for anyone outside the company.
  Asked by Chris: "will it work for someone outside the company?" Yes if
  their `claude` is installed and logged in; otherwise `lab_key`.
- **Notebook 14 facts, checked live** (through the gateway, and once with
  `lab_key`): pass a model *alias* (`haiku`), because the gateway rejected
  the raw ID `claude-haiku-5-5` ("not supported by vertex-ai");
  `setting_sources=[]` isolates runs from personal settings (the default
  loads all of them); a `PreToolUse` hook must return
  `hookSpecificOutput` with `permissionDecision: "deny"`, and a decision at
  the top level is **silently ignored** (the tool ran); subagents use the
  built-in `Agent` tool and their messages carry `parent_tool_use_id`; a
  background subagent can produce two `ResultMessage`s; hitting
  `max_turns` yields `error_max_turns` and then `query()` raises
  `ResultError`.
- **Notebook 17 (Claude Code headless), facts checked live** on Claude
  Code 2.1.334: permission modes are `manual`, `acceptEdits`, `plan`,
  `dontAsk`, `auto`, `bypassPermissions` (the stream-json `init` event
  still reports `manual` as `default`); headless, `manual` and `dontAsk`
  deny a write, `acceptEdits` allows it, `plan` writes nothing. A deny rule
  `Write(secrets.txt)` is accepted and matches nothing (the file was
  written); `Edit(secrets.txt)` blocks it, because `Edit(<path>)` rules
  cover every editing tool. A `PreToolUse` command hook exiting 2 blocks
  the write and Claude reports its stderr. CLAUDE.md from the working
  directory upward is concatenated (the subfolder's REDWING beat the
  root's BLUEBIRD); `--setting-sources local` loads no project CLAUDE.md.
  `--max-turns` still works but is no longer in `--help`. Each headless
  run costs about half a cent (Claude Code's system prompt), $0.03 in
  `plan` mode.
- **Notebook 09 (thinking and effort), facts checked live on Haiku 5.5:**
  with no parameters, adaptive thinking ran (about 200 thinking tokens)
  and the thinking block's text was empty (display omitted by default on
  5.x) while the tokens were billed; `display: "summarized"` returns text.
  Effort low/medium/high/xhigh/max gave 0/~200/~200/245/344 thinking
  tokens, all with the right answer. `max_tokens` 200 at effort high
  spent all 200 on thinking: `stop_reason: max_tokens`, no text block.
  `thinking: disabled` works at medium; with effort `max` it is a 400;
  `budget_tokens` is a 400.
- **Notebook 01 (messages basics), facts checked live:** a
  mid-conversation `{"role": "system"}` message is accepted on Haiku 5.5
  only right after a `user` message (or an assistant turn ending in a
  server-tool result); after an assistant turn it is a 400 ("role
  'system' must follow a 'user' message..."). Ollama accepts it anywhere.
  Continuing a cut-off reply by ending on the partial assistant turn is a
  400 (prefill); if the partial reply is only a thinking block, the 400
  says "the final block in an assistant message cannot be thinking". At
  very small `max_tokens`, Haiku 5.5's adaptive thinking can use the whole
  budget, so the notebook disables thinking for that demonstration.
- **Notebook 02 (model options), facts checked live:** the Models API
  lists 14 models with `max_input_tokens`, `max_tokens`, `capabilities`
  and `lifecycle` (`active` / `deprecated`, e.g. Opus 4.5); a retired
  model (Sonnet 4.5) is a 404 from `models.retrieve`. The same text counts
  368 tokens on Haiku, Sonnet and Opus 5.5. The same short answer cost
  $0.00005 / $0.0010 / $0.0024 on the three tiers (about 45x). Four
  identical requests gave three different answers on Claude.
- **Notebook 07 (vision, documents, files), facts checked live:** a
  240x160 PNG cost about 90 input tokens on Haiku 5.5; qwen3.5:4b read the
  same chart correctly. A two-page, 75-word PDF counted 3,313 tokens vs
  143 for the same text (about 23x). PDF citations come back as
  `page_location` with page numbers and `cited_text`. The Files API is in
  the stable SDK namespace (`client.files.upload/delete`); a document
  block with `{"type": "file", "file_id": ...}` worked on plain
  `messages.create`. Fixtures `data/bars.png` and `data/store-policy.pdf`
  are generated without dependencies (a one-off script in `.scratch/`).
- **Notebook 10 (tokens and batches), facts checked live:** a
  four-request batch ended in 84 s and 123 s on two runs; results came
  back in a different order each time; a request ending in an assistant
  turn came back `errored` (the prefill message) while the other three
  `succeeded`; the batch cost half the synchronous price. The batch cell
  is guarded by a `"confirm": False` knob that prints the estimate first
  (§6.3); the test runner flips it in memory with `RUN_CONFIRM=1`.
- **Notebook 12 (MCP):** client-side MCP against `data/shop_mcp_server.py`
  over stdio, on both providers. The installed `mcp` is 2.3.0 (a
  dependency of the Agent SDK): `FastMCP` is now `MCPServer`, fields are
  snake_case (`input_schema`, `is_error`), and only a `ToolError`'s
  message reaches the client (any other exception becomes a generic
  "Error executing tool"). In Jupyter the stdio client must get a real
  file as `errlog` (the kernel's stderr has no `fileno`), so the server's
  log goes to `.scratch/mcp-server.log`. The API's MCP connector cell is
  opt-in (needs a remote server URL) and **not verified live**; its shape
  (`mcp-client-2026-09-15`, `mcp_servers`, `mcp_toolset`) follows the docs.
- **Notebook 16 (security), observed live:** with emails pasted into the
  prompt and a send tool available, llama3.2:3b obeyed the injected
  instruction and called `send_email` to the attacker's address; Claude
  Haiku 5.5 declined. With the content wrapped (tags neutralized) and a
  code gate on `send_email`, nothing reached an outside address on either
  provider; the exercise's own check is deterministic (no model involved).
  A scan of `logs/` found the API key in no log file.
- **Step 6 (export-questions):** extraction is deterministic (each
  "Which would you choose" item and each `fix` exercise, with the
  starter's broken code as the exhibit); drafting uses Claude through
  labkit with structured outputs whose schema restricts `objective` to
  the notebook's skills and `tiebreaker` to the trainer's own names.
  Drafts are validated against the trainer's data, correct answers are
  rotated across A–D, and a report flags anything to review (an unknown
  tiebreaker or objective, or a correct option that is the longest).
  Output goes to `exports/` (git-ignored) for hand review; nothing is
  written into the trainer repo.
- **Step 7:** README, CLAUDE.md (points to the notebook-author skill and
  the guides, and records the key, spend and endpoint-security rules),
  `index.html` (GitHub Pages overview) and `docs/how-it-works.html`.
- **Step 8 (full pass, 2026-12-03):** 51 fresh-kernel runs (32 worked
  runs across both providers, 19 starters on their default provider).
  Worked notebooks: 0 errors (the 2 "FAIL" lines in 13 on Ollama are
  grades in its prompt-comparison table, not failed checks). Starters
  fail only at their exercises, after one fix: 05's follow-up cell now
  catches any exception, because on Ollama an empty results message
  breaks response parsing with a `TypeError` rather than an API error.
  Claude cost of the whole pass: $0.0197 across 157 logged calls (Haiku
  5.5), plus a fraction of a cent for raw-SDK cells, which are not
  logged; notebooks 14 and 17 bill Claude Code usage to the user's own
  login (gateway), a few cents per run.
- **Step 6 first export:** 110 sources, 110 drafts; every tiebreaker and
  objective validated against the trainer; correct answers spread A 28 /
  B 28 / C 27 / D 27. The first run flagged 47 drafts whose correct option
  was the longest, and fix-exercise stems mentioned "a study notebook";
  the drafting step now retries with that feedback and forbids lab terms.
- **First export reviewed (2026-12-04):** four reviewers checked the 110
  drafts against this section, the source notebooks and the docs. 12 were
  dropped, every one a duplicate (a notebook often teaches one point as both
  a decision and a fix exercise); 73 were reworded, 25 kept as drafted. The
  commonest fixes: distractors built on `temperature` (11 items), exhibits
  using `claude-sonnet-4-5`, retired 2026-11-30 (9), and lab wording. Others
  were single facts: overriding `timeout` does disable the SDK's long-request
  `ValueError`; the Files API saves the re-upload, not tokens; a stream cut
  off on 4.6+ models can be resumed with a user turn as well as retried. The
  98 keepers became the trainer's CCDV-F set dv_set6 (DV-369 to DV-466,
  trainer PR merged 2026-12-04), taking that bank from 300 to 398.
  `export_questions.py` now feeds the lessons back: the prompt forbids
  sampling-parameter fixes and non-current model ids, `check()` flags both
  (it finds all 20 in the first export), and the report lists possible
  duplicates by answer-word overlap (32 pairs, 8 of the 12 known ones), as a
  hint for the reviewer rather than a flag.
- **Generated notebooks declare nbformat 4.4**, which does not require
  cell ids, so rebuilding a notebook does not churn ids in the diff.
- **Beta features are called through `client("claude").beta.messages`**
  directly in the notebook, not through labkit's `call`, which wraps the
  stable `messages.create`. Extend labkit only if several notebooks need
  beta calls rendered.

### Move to Python (2026-12-02)

**Decision:** replace Deno and TypeScript with Python throughout: labkit,
scripts, notebooks, template, docs. Deno's kernelspec and the `%TEMP%`
scratch folder removed; Deno itself to be uninstalled once no editor
holds its kernel open.

**Why:** the company's endpoint security raised repeated alerts,
"Attacker Behavior Analytics > Suspicious Process - Payload Execution via
Deno with Permissive Sandbox Flags". Deno has been used by malware as a
script loader with blanket permissions, so the pattern is a detection in
its own right. Contributing causes, worst first: test scripts run with
`deno run -A` from `%TEMP%`; a Python venv in `%TEMP%` launching
`deno.exe`; and the Deno Jupyter kernel itself, which always runs with
full permissions and cannot be restricted. The last one meant every
notebook session matched the pattern, for Chris and for anyone cloning
the lab. Node with a TypeScript kernel was rejected: the last `tslab`
release was in June 2024 and the last `ijavascript` one in November 2021.

**What changed:**
- `labkit/` is Python with the `anthropic` SDK (2.16.0). Same design and
  behavior; Python names (`load_preset`, `model_for`, `message_text`,
  keyword options such as `allow_unsupported=True`), `run` is a `with`
  block, and `inspect.ts` became `render.py`. Request params are dicts.
- `flush()` is gone: the standard Python kernel delivered 400 of 400
  printed lines, three runs out of three, where the Deno kernel lost some.
- Scripts are Python (`scripts/*.py`), run through `lab.py`. Gate: mypy,
  ruff (lint and format check), audit, strip-check, check-starters.
  Deno's per-task permissions have no Python equivalent; nothing in the
  scripts needs more than reading and writing repo files.
- Supply-chain guard kept: `uv pip compile --exclude-newer 2026-12-01`
  refuses versions newer than the cutoff, as Deno's minimum dependency
  age did. `tzdata` added (Windows has no IANA timezone database;
  notebook 05's `get_time` needs it).
- Starter markers are `# @keep` / `# @starter`; a kept function keeps its
  docstring so the stub is valid Python.
- Python SDK specifics found while porting: it also reads
  `ANTHROPIC_BASE_URL` when `base_url` is unset (the pin stays); it raises
  `ValueError` for long non-streaming requests; its `MessageStream`
  yields convenience events (`text`, `thinking`, `input_json`...) on top
  of the raw API events, so labkit and notebook 03 tell them apart; a
  field Ollama omits (`stop_reason` in `message_start`) reads as `None`,
  the same as Claude's `null`.
- Notebook 08's `max_tokens` raised from 60 to 150: Haiku 5.5's adaptive
  thinking shares the budget, and one turn came back with no text.

**Verified after the move:** `python lab.py check` passes; notebooks 00,
03, 05 and 06 run on Claude and Ollama, 08 on Claude, and every starter
fails only at its unsolved exercises.

---

## Future work (out of scope for v1)

- A small web front end that reads `logs/*.jsonl` and replays runs as a
  timeline, if notebook output proves too cramped.
