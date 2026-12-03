# Anthropic Notebook Lab

Learn the Claude API by writing the code, one Jupyter notebook per topic,
and seeing every request, response, token count and cost right under the
cell that caused it.

Built for the **Claude Certified Developer – Foundations (CCDV-F)** exam.
Where [anthropic-chat-lab](https://github.com/cjsharp1/anthropic-chat-lab)
lets you turn dials and watch, this lab has you write the request, handle
the stream, close the tool loop and price the cache yourself, in small
cells against the real SDK.

Every topic ships twice: a **worked** notebook with every cell filled in,
and a **starter** with the exercise cells left as `TODO`s. You solve the
starter; the worked notebook is the answer key.

It runs on your machine. Notebooks talk to Claude (with your API key) or
to a local model in [Ollama](https://ollama.com) (free, no key), through
the same SDK.

📄 **[Project overview](https://cjsharp1.github.io/anthropic-notebook-lab/)**
— a one-page tour without cloning anything.

---

## What you need

| | |
|---|---|
| **Python 3.12** | And [uv](https://docs.astral.sh/uv/) (recommended) or pip |
| **VS Code** | With the Jupyter extension (any Jupyter front end works) |
| **An Anthropic API key** | For the Claude cells. From [console.anthropic.com](https://console.anthropic.com/settings/keys). Not needed for local runs |
| **Ollama** (optional) | For free local runs: `ollama pull llama3.2:3b` and `ollama pull qwen3.5:4b` |
| **Claude Code** (optional) | For notebooks 14 and 17, installed and logged in (`claude --version`) |
| **A few cents** | A full run of every notebook on Claude Haiku 5.5 cost about $0.02 on the API key (measured); notebooks 14 and 17 also use your Claude Code login, at a few cents per run. Every cell shows its cost |

---

## Setup

**1. Create the environment** (from the repo root):

```bash
uv venv .venv
uv pip sync requirements.txt --python .venv
```

Without uv: `python -m venv .venv`, then
`.venv/bin/pip install --no-binary claude-agent-sdk -r requirements.txt`
(on Windows, `.venv\Scripts\pip`). The `--no-binary` keeps the Agent SDK
from bundling its own copy of Claude Code; uv applies that rule from
`pyproject.toml` automatically.

**2. Add your key** (skip it to run locally only):

```bash
cp .env.example .env          # Windows: Copy-Item .env.example .env
```

Paste your key after `ANTHROPIC_API_KEY=`, then check it:

```bash
.venv/bin/python lab.py check-env      # Windows: .venv\Scripts\python lab.py check-env
```

It never prints the key.

**3. Install the commit hook** (once per clone; it refuses commits that
still carry notebook outputs):

```bash
.venv/bin/python lab.py hooks
```

**4. Open a notebook** in VS Code and pick the `.venv` interpreter as the
kernel. Start with `notebooks/00-setup.ipynb`.

---

## How to study

1. Open a **starter** (`starters/NN-*.ipynb`) and save a copy as
   `NN-*.mine.ipynb` (git-ignored, so regenerating starters never
   overwrites your work).
2. Read the opening cell: the concept, what to watch for, and what the
   exam cares about.
3. Run the cells in order. Each `TODO` cell states its **Goal** and a
   **Hint**; the cell after it checks your answer and prints `pass` or
   `FAIL`.
4. Compare with the worked notebook (`notebooks/NN-*.ipynb`).
5. Finish with **Which would you choose**: exam-style decisions, each with
   the principle that decides it and a link to the official docs.
6. Mark your progress in `docs/coverage.md` (`worked` → `solved` →
   `confident`) and see where you stand:

```bash
.venv/bin/python lab.py coverage
```

Exercises come in three kinds: **write** the code, **predict** the
output before running it, and **fix** a deliberately broken cell.

---

## The notebooks

Exam domains: D1 Agents and Workflows (17%), D2 Applications and
Integration (20%), D3 Claude Code (8%), D4 Eval, Testing and Debugging
(10%), D5 Model Selection and Optimization (12%), D6 Prompt and Context
Engineering (15%), D7 Security and Safety (8%), D8 Tools and MCP (10%).

| # | Notebook | Domains | Runs on |
|---|---|---|---|
| 00 | Setup: first call, reading a `Message` | D2, D7 | both |
| 01 | Messages basics: roles, state, stop reasons | D2 | both (some cells Claude only) |
| 02 | Model options: tiers, tokens, pinning, no `temperature` | D5, D2 | Claude (one cell both) |
| 03 | Streaming: events in order, and the bugs in them | D2 | both |
| 04 | Structured output and defensive parsing | D6, D2 | both (structured cells Claude only) |
| 05 | Tool use: definitions, `tool_choice`, parallel calls | D8, D2 | both (some cells Claude only) |
| 06 | The agent loop, written by hand | D1 | both |
| 07 | Vision, documents, citations, Files API | D2, D6 | both (PDF and files cells Claude only) |
| 08 | Prompt caching | D5 | Claude |
| 09 | Thinking and effort | D5 | Claude |
| 10 | Token counting and Message Batches | D5, D2 | Claude |
| 11 | Errors and retries (with a scripted fake API) | D2 | Claude + local fake server |
| 12 | MCP: tools from a server | D8 | both |
| 13 | Evals: golden sets, graders, calibrated judges | D4, D5 | both |
| 14 | The Claude Agent SDK: hooks, subagents, caps | D1, D7 | Claude Code |
| 15 | Context engineering: prompt revision, pruning, compaction | D6 | both (betas Claude only) |
| 16 | Security: injection, guardrails in code, keys | D7 | both |
| 17 | Claude Code headless: CLAUDE.md, settings, permissions, hooks | D3, D7 | Claude Code |
| 99 | Scratch: free play with every preset | — | both |

`docs/coverage.md` maps every exam skill to the notebooks and exercises
that teach it.

---

## What you see under each cell

Every call made through `labkit` (the lab's helpers) renders:

- a one-line **summary**: provider, model, `stop_reason`, tokens in /
  out / cache write / cache read, cost, time
- the **request** as sent and the **response**, as collapsible JSON trees
- for multi-call runs, a numbered **timeline** with a total

…and is appended to `logs/<date>.jsonl` (git-ignored). The helpers wrap
the SDK only to observe it: they return the SDK's own objects, and each
notebook shows the raw SDK call before using them. `docs/labkit.md` is
the reference.

On the local provider, labkit refuses fields Ollama would silently
ignore (`tool_choice`, structured output, caching...) and requests Claude
would reject (`temperature`, prefill...), with the reason, so a local run
never teaches the wrong lesson.

---

## Tasks

Run with the venv's Python: `python lab.py <task>`.

| Task | What it does |
|---|---|
| `check-env` | What is in `.env`, without revealing the key |
| `check` | The full gate: typecheck, lint, comment audit, no outputs, starters up to date |
| `strip` | Clear notebook outputs (run before committing) |
| `starters` | Regenerate `starters/` from `notebooks/` |
| `new <NN>-<name>` | A new topic notebook from the template |
| `coverage` | Readiness, weighted by exam weight |
| `export-questions` | Draft trainer questions from the notebooks into `exports/` |
| `hooks` | Install the pre-commit hook |

---

## Layout

```
labkit/       the helpers notebooks import (call, stream, run, session, ...)
notebooks/    worked notebooks (edit these)
starters/     generated from notebooks/ (never edit)
presets/      request shapes too big for a knobs cell
data/         fixtures: an image, a PDF, a small MCP server
scripts/      the tasks behind lab.py
templates/    the skeleton for new notebooks
docs/         coverage map, authoring guide, labkit and preset references
PLAN.md       the build plan and its decision log (every fact, with its source)
```

---

## Safety notes

- The API key lives only in `.env` (git-ignored). labkit never prints or
  logs it, and pins `https://api.anthropic.com` so a shell-level
  `ANTHROPIC_BASE_URL` (Claude Code behind a gateway sets one) cannot
  redirect it.
- Notebooks are committed with outputs cleared; the pre-commit hook
  enforces it.
- Notebooks 14 and 17 run Claude Code with your own Claude Code login by
  default (`"agent_auth": "inherit"`), or this repo's key
  (`"lab_key"`). Notebook 17 experiments in
  `~/anthropic-notebook-lab-sandbox/` and deletes it at the end.
- Throwaway files go in `.scratch/` (git-ignored), never in system temp
  folders.

## License

MIT. See [LICENSE](LICENSE).
