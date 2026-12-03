# labkit reference

Every public function, class and constant in `labkit/`. Notebooks import
from the package (`from labkit import ...`); the modules are listed so a
reader can find where each helper lives. `python lab.py audit-comments`
fails if a public name is missing from this page.

Rules every helper follows (PLAN.md §5):

- It **observes** the SDK; it never hides it. The request goes out
  unchanged, and the SDK's own objects come back untouched.
- It never changes a request silently. Anything labkit adds is shown in
  the rendered request (today, only `stream: true` from
  `messages.stream()`).
- The API key is never rendered, printed or logged.

Python since 2026-12-02 (PLAN.md §11, "Move to Python"). Request params are
plain dicts, exactly as `client.messages.create(**params)` takes them.

---

## Notebook API (`from labkit import ...`)

### `call(params, *, provider, label=None, allow_unsupported=False, quiet=False, open=False)` (trace.py)

One non-streaming `client.messages.create(**params)`. Returns the SDK
`Message`, unchanged.

| Option | Meaning |
|---|---|
| `provider` | `"claude"` or `"local"`. Required, so every cell says where it went. |
| `label` | Name in the title, the timeline and the log. |
| `allow_unsupported` | Send to local even when the guard objects. For "watch Ollama ignore it" demos. |
| `quiet` | Render nothing; still logged and counted. For loops. |
| `open` | Start the request/response trees expanded. |

- **Renders**: title (`#n label · run: name`), summary line, the answer
  text, the request and the response as collapsible trees.
- **Logs**: one line in `logs/<date>.jsonl` (`kind: "call"`).
- **Errors**: rendered (status, type, message, request id), then
  re-raised unchanged, so `except anthropic.RateLimitError:` works.
- **Provider**: the guard runs first on `"local"` (see `check_request`).

```python
msg = call({"model": model, "max_tokens": 100, "messages": messages}, provider=knobs["provider"], label="first try")
```

### `stream(params, *, provider, ..., on_event=None)` (stream.py)

A streaming call via `client.messages.stream(**params)`. Same options as
`call`, plus `on_event`, called with every raw API event as it arrives.

- **Renders**: the text live as it arrives (one display updated in
  place), then the full view: summary, text, the event list in order
  (runs collapsed, `content_block_delta:text_delta ×12`), request
  (showing `stream: true`) and final message.
- **Logs**: `kind: "stream"`, with the compacted event list. On a failure
  mid-stream, the partial text and the events so far.
- **Returns**: `get_final_message()`.
- **Python detail**: the SDK's `MessageStream` also yields convenience
  events it makes up itself (`text`, `thinking`, `input_json`,
  `citation`, `signature`). labkit shows and passes on only the raw API
  events (`RAW_EVENT_TYPES`).

### `run(name)` (trace.py)

A context manager. Every `call` and `stream` inside the `with` block goes
into one numbered timeline with totals, rendered when the block ends or
raises. Calls inside are logged with `run: name`. Runs do not nest.

```python
with run("agent loop"):
    result = agent_loop(task)
```

### `session()` (trace.py)

Renders every call since the kernel started, with totals, and returns the
totals as a dict (`calls`, `input`, `output`, `cache_write`, `cache_read`,
`cost`, `unpriced`). Assign the result (`totals = session()`), or Jupyter
echoes the dict.

### `show(value, title="value")` (render.py)

Renders any value, SDK objects included, as a collapsible JSON tree. Long
strings (base64 images) are shortened with their length shown.

### `load_preset(name, **overrides)` (presets.py)

Reads `presets/<name>.json`, drops `$`-prefixed note keys, merges the
keyword overrides over it (top level only; lists replaced) and checks
that `model`, `max_tokens` and `messages` are present. See
`docs/presets.md`.

### `client(provider)` (client.py)

The cached SDK client. Claude: `anthropic.Anthropic(api_key=...,
base_url="https://api.anthropic.com")` with the key from this repo's
`.env`; raises a clear error when there is none. Local: Ollama's base URL
and a dummy key. Use it for the "raw SDK call" cell and for endpoints
labkit does not wrap (`count_tokens`, batches).

### `model_for(provider, job="text")` (client.py)

Default model for `"text"` or `"vision"`. Claude: `claude-haiku-5-5`.
Local: `LOCAL_MODEL` / `LOCAL_VISION_MODEL` from `.env`, else
`llama3.2:3b` / `qwen3.5:4b`.

### `reset_clients()` (client.py)

Forgets cached clients and the parsed `.env`. Run after editing `.env`
instead of restarting the kernel.

### `SDK_VERSION` (client.py)

The installed `anthropic` version. Printed by every setup cell.

### `message_text(message)` (trace.py)

The text blocks of a `Message`, joined. Filters by `block.type == "text"`
rather than reading `content[0]`.

### `summarize_usage(usage, model, provider, *, batch=False)` (usage.py)

Names and prices a `usage` object (SDK object or dict): a `UsageSummary`
with `input`, `output`, `cache_write_5m`, `cache_write_1h`, `cache_read`,
`total_input`, `cost` (None when the model is not priced) and `notes`.
`batch=True` applies the 50% discount. Local calls cost 0 and are noted as
approximate.

### `format_cost(dollars)` (usage.py)

`$0.000009` below a cent, `$0.0123` below a dollar, `$1.23` above;
`"unpriced"` for None.

### `GuardError` (providers.py)

Raised when the guard refuses a local request. `reasons` lists each
problem; the message says how to switch provider or override.

### `Provider` (providers.py)

`Literal["claude", "local"]`.

### `claude_code_env(auth)` (client.py)

Environment overrides for a Claude Code child process: the Agent SDK's
`ClaudeAgentOptions(env=...)` in notebook 14, and `claude -p` in notebook
17. `auth` is one of `CLAUDE_CODE_AUTH`:

- `"inherit"`: returns `{}`; the process uses whatever your own `claude`
  uses (your login, or a gateway configured in your shell).
- `"lab_key"`: this repo's `.env` key and `https://api.anthropic.com`, with
  every gateway-related variable blanked for that process
  (`ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_CUSTOM_HEADERS`, model mappings,
  Bedrock/Vertex switches), so nothing from a gateway setup travels to
  Anthropic and the `haiku`/`sonnet`/`opus` aliases map to public models.

The key never leaves client.py's control: notebooks pass the returned dict
straight to the SDK and never print it.

### `FakeAPI(script)` (fake_api.py)

A loopback HTTP server (127.0.0.1, random port) that answers
`POST /v1/messages` from a script, for watching the SDK's retry behavior
without real rate limits or cost (notebook 11). Use it as a context
manager; `api.client(**options)` returns a real `anthropic.Anthropic`
pointed at it (options such as `max_retries`, `timeout` pass through), and
`api.attempts` lists every HTTP request received (`at` seconds, `status`).
The last scripted response repeats once the script runs out.

```python
with FakeAPI([error(529, "overloaded_error"), ok()]) as api:
    api.client().messages.create(**params)
    print(len(api.attempts))  # 2: one retry
```

Script entries are `Scripted` objects (status, JSON body or SSE events,
headers, delay), built with:

- `ok(text="ok", delay=0)`: a normal 200 reply.
- `error(status, error_type, headers=None)`: an error in Anthropic's
  format, e.g. `error(429, "rate_limit_error", {"retry-after": "1"})`.
- `sse_ok(text_parts)`: a complete streamed reply.
- `sse_fail_midway(text_parts, error_type="overloaded_error")`: a stream
  that sends some text, then an `error` event, under HTTP status 200.

---

## Internals

Public in their modules, for other labkit modules; notebooks rarely need
them.

### providers.py

- `check_request(provider, params)`: returns a `GuardResult`
  (`errors`, `warnings`). Empty for Claude. For local, errors on: sampling
  parameters, prefill, `budget_tokens` thinking (Claude rejects these);
  `tool_choice`, `output_config`, `cache_control`, `metadata`, adaptive
  thinking, `mcp_servers`, document blocks (Ollama ignores or fails on
  these). Warns on `stop_sequences` (Ollama reports `end_turn`), images
  on a text-only model, and qwen without `thinking` disabled. PLAN.md §11
  D7 has the evidence.
- `DEFAULT_MODELS`, `CLAUDE_BASE_URL`, `DEFAULT_OLLAMA_BASE_URL`.

### client.py

- `REPO_ROOT`: found from the module's own location, so `.env`, `logs/`
  and `presets/` resolve the same from `notebooks/` and `starters/`.
- `base_url_for(provider)`: shown in each rendered request.
- `redact_key(value)`: replaces the key anywhere in a value; applied to
  everything logged.

### trace.py

- `guard(params, provider, allow_unsupported, title)`: runs
  `check_request`; renders and raises on refusal; returns warnings.
- `call_title(kind, label)`, `record_call(record)`, `current_run_name()`,
  `CallRecord`: run and session bookkeeping shared with stream.py.
- `describe_error(error)`: `status`, `type`, `message`, `request_id`
  from an SDK error or a connection failure.

### stream.py

- `RAW_EVENT_TYPES`: the event types the API itself sends.
- `event_name(event)`: `"content_block_delta:text_delta"` style names.
- `compact_events(names)`: collapses consecutive repeats, keeps order.

### render.py

- `display(html, text, *, updatable=False)`, `update_display(handle,
  html, text)`: IPython displays; with `updatable=True`, `display`
  returns a handle that `update_display` replaces in place. Outside a
  kernel, `display` prints `text`.
- `in_notebook()`, `to_jsonable(value)` (SDK objects become plain JSON via
  `model_dump`), `esc(text)`.
- `render_call(view)` with `CallView`, `summary_line(usage, stop, ms)`,
  `json_tree(value, open_depth)`, `text_html(text)`.

### usage.py

- `PRICES` (model ID → `Rates`), `PRICES_CHECKED`, `UsageSummary`.
  Prices checked 2026-12-02 (PLAN.md §11 D4).

### presets.py

- `read_preset(name)` returns the raw file, notes included.

### log.py

- `append_log(entry)`. Never raises; a write failure is only a warning.
