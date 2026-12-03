# CCDV-F coverage map

Maps every skill in the official exam guide to the notebooks that teach
it. It drives build order and study order: work on the highest-weight,
least-covered rows first.

- Source: *Claude Certified Developer – Foundations Exam Guide* v1.1,
  effective 2026-12-07, linked from
  https://anthropic-partners.skilljar.com/page/partner-certifications
  (checked 2026-12-02).
- Skill IDs (`DVF-n.n`) and trainer domain keys (`v1`–`v8`) match the
  Anthropic Certification Trainer (`src/data/data-sim-objectives-dv.js`,
  `src/data/data-exams.js`), so exported questions line up (PLAN.md §4.6).
- Skill weight is the guide's domain weight split evenly across that
  domain's skills. The guide does not weight individual skills, so treat
  this as an estimate.
- Status: `not started` → `worked` (worked notebook built) → `solved`
  (solved from the starter) → `confident`. `python lab.py coverage`
  will read this table and print weighted progress.
- Exercise IDs are `NN-<type>-<short-name>`, added as notebooks are built.

## Domains

| Guide # | Domain | Weight | Trainer key | Skills |
|---|---|---|---|---|
| D1 | Agents and Workflows | 17% | v3 | 3 |
| D2 | Applications and Integration | 20% | v1 | 4 |
| D3 | Claude Code | 8% | v7 | 2 |
| D4 | Eval, Testing, and Debugging | 10% | v8 | 2 |
| D5 | Model Selection and Optimization | 12% | v2 | 3 |
| D6 | Prompt and Context Engineering | 15% | v4 | 4 |
| D7 | Security and Safety | 8% | v6 | 3 |
| D8 | Tools and MCP | 10% | v5 | 3 |

## Skills

| Skill | Name | ≈Weight | Notebooks | Exercises | Status |
|---|---|---|---|---|---|
| DVF-1.1 | Architecture and Runtime Selection (workflow vs agent, orchestrator/subagents, self-hosted vs managed runtime) | 5.7% | 06, 14 | 06 decision 4, 14-write-options-with-pricer | worked |
| DVF-1.2 | Agent SDK Construction and Hooks | 5.7% | 14 | 14-predict-hook-deny, 14-fix-deny-gizmos, 14-write-options-with-pricer | worked |
| DVF-1.3 | Agent Pattern Diagnosis (from a trace) | 5.7% | 06, 14 | 06-fix-is-done, 06-write-agent-loop, 06-predict-iterations | worked |
| DVF-2.1 | Messages API Mechanics (structure, tools, streaming, vision, thinking, caching, structured output, stop reasons; realtime vs batch) | 5.0% | 01, 03, 04, 05, 07, 08, 09, 10 | 00-predict-max-tokens, 03-predict-stop-reason, 03-write-collect, 05-predict-tool-choice, 08-predict-cache-reuse, 04-predict-schema-rules, 01-write-chat, 01-predict-stop-sequence, 01-fix-continue-reply, 07-predict-pdf-tokens | worked (00, 03, 04, 05, 08 built; 01, 07, 09, 10 to come) |
| DVF-2.2 | Application Boundary and Surface Behavior | 5.0% | 00, 07 | 01-write-chat (state lives in the app) | worked (partial: statelessness in 00/01; surfaces study elsewhere) |
| DVF-2.3 | Configuration and SDLC Integration (CLAUDE.md, settings.json, model pinning, prompt versioning, CI) | 5.0% | 02, 13, 17 | 02-write-check-pinned, 17-fix-deny-rule | worked (pinning in 02, settings in 17; CI study elsewhere) |
| DVF-2.4 | Integration Resilience (stream events, error classes, Files API) | 5.0% | 03, 07, 11 | 03-fix-chunked, 11-predict-retries, 11-fix-is-retryable, 11-write-stream-with-retry | worked |
| DVF-3.1 | Claude Code Operation (sessions, CLAUDE.md hierarchy, settings.json, permission modes, headless runs) | 4.0% | 17 | 17-predict-claude-md | worked |
| DVF-3.2 | Claude Code Customization and Extension (Skill, plugin, rules file, hook, subagent, slash command) | 4.0% | 17 | 17-write-hook-settings, 17 decision 4 | worked; the surfaces part (desktop, IDE, web, mobile) is study elsewhere: https://code.claude.com/docs |
| DVF-4.1 | Evaluation Design (golden sets, regression, calibrated LLM judges) | 5.0% | 13 | 13-predict-code-grader, 13-write-judge, 13-fix-pass-rate | worked |
| DVF-4.2 | Failure-Mode Diagnosis (integration vs model) | 5.0% | 13, 06, 04 | 13-fix-pass-rate, 04-write-extract-review, 06-fix-is-done | worked |
| DVF-5.1 | Generation Mechanics and Model Options (tokens, context, non-determinism, adaptive thinking, effort) | 4.0% | 02, 09 | 09-predict-starved-budget, 09-write-answer-or-reason, 09-fix-request-for, 02-predict-tier-cost, 02-fix-consistent-request | worked |
| DVF-5.2 | Model Tier Selection and Release Planning | 4.0% | 02, 13 | 13 comparison (regression check), 02-write-check-pinned, 02-predict-tier-cost | worked |
| DVF-5.3 | Cost Diagnosis and Optimization (cache breakpoints, batch, token budgets) | 4.0% | 08, 10 | 08-fix-timestamp, 08-write-rolling-breakpoint, 10-write-estimate, 10-predict-batch-results, 10-fix-attach-answers | worked |
| DVF-6.1 | Context Management for Long-Running Sessions | 3.75% | 15, 06 | 15-fix-trim-history, 15-write-prune-tool-results, 15-predict-context-editing | worked |
| DVF-6.2 | Prompt Revision | 3.75% | 15, 13 | 15-write-prompt-v2 | worked |
| DVF-6.3 | Structured Output and Defensive Parsing | 3.75% | 04 | 04-fix-parse-reply, 04-write-extract-review, 04-predict-schema-rules | worked |
| DVF-6.4 | Grounding and Source Citation | 3.75% | 07 | 07-predict-pdf-tokens, 07-write-with-footnotes, 07-fix-grounded-system | worked |
| DVF-7.1 | Prompt Injection and Jailbreak Defense | 2.7% | 16 | 16-fix-wrap-untrusted, 16-write-run-send-email | worked |
| DVF-7.2 | Deterministic Guardrails and Least Privilege | 2.7% | 16, 14, 17 | 14-fix-deny-gizmos, 17-fix-deny-rule, 17-write-hook-settings, 16-write-run-send-email, 16-predict-least-privilege | worked |
| DVF-7.3 | API Key and Credential Handling | 2.7% | 16, 00 | 16 key scan and decisions 4-5, 00 setup | worked |
| DVF-8.1 | Tool Design and Response Shaping | 3.3% | 05, 06 | 05-write-tool-results, 05-fix-with-note, 06-write-run-tools, 12-fix-to-tool-result | worked |
| DVF-8.2 | MCP Server Development and Integration | 3.3% | 12 (+ anthropic-mcp-lab) | 12-write-to-api-tools, 12-fix-to-tool-result | worked |
| DVF-8.3 | Capability Mechanism Selection | 3.3% | 12 | 12 decisions 3, 4, 6; 17 decision 4 | worked |

## Gaps

- **D3 Claude Code (8%)**: notebook 17 covers the CLI, config and
  extension choices; Claude Code's other surfaces (desktop, IDE, web,
  mobile) are study elsewhere.
- **DVF-2.2 / DVF-2.3** are partly about deployment surfaces and repo
  configuration, which notebooks only touch. The guide's "How to Prepare"
  section names first-party API vs cloud-platform differences: study
  elsewhere.
