# labkit reference

Every function, class and constant exported from `labkit/`. Notebooks
import from `labkit/mod.ts`; the other modules are listed so a reader can
find where each helper lives. `deno task audit-comments` fails if an
export is missing from this page.

Rules every helper follows (PLAN.md §5):

- It **observes** the SDK; it never hides it. The request goes out
  unchanged, and the SDK's own objects come back untouched.
- It never changes a request silently. Anything labkit adds is shown in
  the rendered request (today, only `stream: true` from
  `messages.stream()`).
- The API key is never rendered, printed or logged.

Draft, step 2 (2026-12-02). Finished in step 4 once real notebooks have
used it.

---

## Notebook API (`labkit/mod.ts`)

### `call(params, options)` (trace.ts)

```ts
call(params: Anthropic.MessageCreateParamsNonStreaming, options: CallOptions): Promise<Anthropic.Message>
```

One non-streaming `client.messages.create(params)`.

- **Renders**: title (`#n label · run: name`), summary line, the answer
  text, the request and the response as collapsible trees.
- **Logs**: one line in `logs/<date>.jsonl` (`kind: "call"`).
- **Returns**: the SDK `Message`, unchanged.
- **Errors**: rendered (status, type, message, request id), then
  rethrown unchanged, so `catch (e) { if (e instanceof
  Anthropic.RateLimitError) ... }` works.
- **Provider**: the guard runs first on `"local"` (see `checkRequest`).

```ts
const msg = await call({ model, max_tokens: 100, messages }, { provider: knobs.provider, label: "first try" });
```

### `CallOptions` (trace.ts)

| Field | Meaning |
|---|---|
| `provider` | `"claude"` or `"local"`. Required, so every cell says where it went. |
| `label` | Name in the title, the timeline and the log. |
| `allowUnsupported` | Send to local even when the guard objects. For "watch Ollama ignore it" demos. |
| `quiet` | Render nothing; still logged and counted. For loops. |
| `open` | Start the request/response trees expanded. |

### `stream(params, options)` (stream.ts)

```ts
stream(params: Anthropic.MessageCreateParamsNonStreaming, options: StreamOptions): Promise<Anthropic.Message>
```

A streaming call via the SDK's `client.messages.stream(params)`.

- **Renders**: the text live as it arrives (one display updated in
  place), then the full view: summary, text, the event list in order
  (runs collapsed, `content_block_delta:text_delta ×12`), request
  (showing `stream: true`) and final message.
- **Logs**: `kind: "stream"`, with the compacted event list. On a failure
  mid-stream, the partial text and events so far.
- **Returns**: `finalMessage()`.

### `StreamOptions` (stream.ts)

`CallOptions` plus `onEvent?: (event) => void`, called with every raw
`MessageStreamEvent` before labkit handles it. Use it in exercises that
inspect events yourself.

### `run(name, fn)` (trace.ts)

```ts
run<T>(name: string, fn: () => Promise<T>): Promise<T>
```

Groups every `call` and `stream` inside `fn` into one numbered timeline
with totals, rendered when `fn` finishes or throws. Calls inside are
logged with `run: name`. Runs do not nest (it throws), and two runs
awaited concurrently would share state: notebooks run one at a time.

### `session()` (trace.ts)

Renders every call since the kernel started, with totals, and returns
the totals (`{ calls, input, output, cacheWrite, cacheRead, cost,
unpriced }`). Assign the result (`const totals = await session()`):
the Deno kernel echoes a bare expression's value even with a semicolon.

### `flush(ms = 100)` (inspect.ts)

Waits for the kernel to deliver what the cell printed. **End every cell
that uses `console.log` with `await flush();`** (the audit checks). The
Deno kernel can report a cell finished before sending its console output,
and the client then drops the late lines, silently and only some of the
time. labkit's own HTML output is awaited and not affected. Measurements
are in the function's comment and PLAN.md §11.

### `show(value, title?)` (inspect.ts)

Renders any value as a collapsible JSON tree. Long strings (base64
images) are shortened with their length shown.

### `loadPreset(name, overrides?)` (presets.ts)

Reads `presets/<name>.json`, drops `$`-prefixed note keys, merges
`overrides` over it (top level only; arrays replaced) and checks that
`model`, `max_tokens` and `messages` are present. See `docs/presets.md`.

### `client(provider)` (client.ts)

The cached SDK client. Claude: `new Anthropic({ apiKey, baseURL:
"https://api.anthropic.com" })` with the key from this repo's `.env`;
throws a clear error when there is none. Local: Ollama's base URL and a
dummy key. Use it for the "raw SDK call" cell and for endpoints labkit
does not wrap (`countTokens`, batches).

### `modelFor(provider, job?)` (client.ts)

Default model for `"text"` (default) or `"vision"`. Claude:
`claude-haiku-5-5`. Local: `LOCAL_MODEL` / `LOCAL_VISION_MODEL` from
`.env`, else `llama3.2:3b` / `qwen3.5:4b`.

### `resetClients()` (client.ts)

Forgets cached clients and the parsed `.env`. Run after editing `.env`
instead of restarting the kernel.

### `SDK_VERSION` (client.ts)

The installed `@anthropic-ai/sdk` version. Printed by every setup cell,
which also makes a silently failed import visible.

### `messageText(message)` (trace.ts)

The text blocks of a `Message`, joined. Filters by `type === "text"`
rather than reading `content[0]`.

### `summarizeUsage(usage, model, provider, options?)` (usage.ts)

Names and prices a `usage` object: `input`, `output`, `cacheWrite5m`,
`cacheWrite1h`, `cacheRead`, `totalInput`, `cost` (null when the model is
not priced), `notes`. `{ batch: true }` applies the 50% discount. Local
calls cost 0 and are noted as approximate.

### `formatCost(dollars)` (usage.ts)

`$0.000009` below a cent, `$0.0123` below a dollar, `$1.23` above;
`"unpriced"` for null.

### `GuardError` (providers.ts)

Thrown when the guard refuses a local request. `reasons` lists each
problem; the message says how to switch provider or override.

### `Provider` (providers.ts)

`"claude" | "local"`.

### `Anthropic` (re-export)

The SDK's default export, at the version pinned in `deno.json`, for
types (`Anthropic.MessageCreateParamsNonStreaming`) and error classes.

---

## Internals

Exported for other labkit modules; notebooks rarely need them.

### providers.ts

- `checkRequest(provider, params)`: returns `GuardResult`, which is
  `{ errors, warnings }`. Empty for Claude. For local, errors on: sampling
  parameters, prefill, `budget_tokens` thinking (Claude rejects these);
  `tool_choice`, `output_config`, `cache_control`, `metadata`, adaptive
  thinking, `mcp_servers`, document blocks (Ollama ignores or fails on
  these). Warns on `stop_sequences` (Ollama reports `end_turn`), images
  on a text-only model, and qwen without `thinking: disabled`. PLAN.md
  §11 D7 has the evidence.
- `DEFAULT_MODELS`, `CLAUDE_BASE_URL`, `DEFAULT_OLLAMA_BASE_URL`.

### client.ts

- `REPO_ROOT`: found from the module's own URL, so `.env`, `logs/`
  and `presets/` resolve the same from `notebooks/` and `starters/`.
- `baseURLFor(provider)`: shown in each rendered request.
- `redactKey(value)`: replaces the key anywhere in a value; applied
  to everything logged.

### trace.ts

- `guard(params, options, title)`: runs `checkRequest`; renders and
  throws on refusal; returns warnings.
- `callTitle(kind, label)`, `recordCall(record)`, `currentRunName()`,
  `CallRecord`: run and session bookkeeping shared with stream.ts.
- `describeError(error)`: `{ status, type, message, requestId }` from
  an SDK error or a connection failure.

### stream.ts

- `eventName(event)`: `"content_block_delta:text_delta"` style names.
- `compactEvents(names)`: collapses consecutive repeats, keeps order.

### inspect.ts

- `display(html, text, displayId?)`, `updateDisplay(html, text,
  displayId)`: Jupyter `display_data` / `update_display_data` through
  `Deno.jupyter.broadcast`. Outside the kernel, `display` prints `text`.
- `inNotebook()`, `newDisplayId()`.
- `renderCall(view)` with `CallView`, `summaryLine(usage, stop, ms)`,
  `jsonTree(value, openDepth)`, `textHtml(text)`, `escapeHtml(text)`.

### usage.ts

- `PRICES`, `PRICES_CHECKED`, `UsageSummary`. Prices checked 2026-12-02
  (PLAN.md §11 D4).

### presets.ts

- `readPreset(name)` returns the raw file, notes included; `Preset` is
  its type.

### log.ts

- `appendLog(entry)` with `LogEntry`. Never throws; a write failure is
  only a warning.
