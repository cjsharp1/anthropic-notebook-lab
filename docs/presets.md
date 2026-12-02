# Preset file format

A preset is a request shape too big for a knobs cell: a long system
prompt, a tool set, a multi-turn conversation. It lives in
`presets/<name>.json` and loads with `load_preset(name, **overrides)`.

Draft, step 2 (2026-12-02).

## Shape

Any Messages API request fields, plus optional note keys that start
with `$`:

```json
{
  "$comment": "What this preset is for and which notebook uses it.",
  "$claudeOnly": "Why, if it uses a field the local provider cannot honor.",
  "system": "You are a concise assistant.",
  "messages": [
    { "role": "user", "content": "What is the Messages API, in one sentence?" }
  ]
}
```

- **Leave out `model` and `max_tokens`** unless the preset only makes
  sense with one model. The knobs cell supplies them, so one preset works
  on both providers.
- **`$` keys are notes.** `load_preset` drops them; they are never sent.
  Use `$comment` on every preset.

## Merge rule

`load_preset(name, **overrides)`:

1. Starts from the file.
2. Drops `$` keys.
3. Applies `overrides` key by key, **top level only**. Overrides win.
4. **Arrays are replaced, never concatenated.** Overriding `tools` means
   "this is the full tool list"; overriding `messages` replaces the
   conversation.
5. Throws if `model`, `max_tokens` or `messages` is still missing, naming
   the preset.

Why so simple: a deep or concatenating merge makes "what was actually
sent?" a puzzle, and this lab exists to make that question trivial. To
add one tool to a preset's list, do it in code where it is visible:

```python
base = load_preset("weather-time-tools", model=model, max_tokens=300)
params = {**base, "tools": [*base["tools"], my_tool]}
```

## Claude-only fields

These fields are refused on the local provider by labkit's guard
(`check_request` in `labkit/providers.py`). A preset that uses any of them
must say so in `$claudeOnly`, and notebooks must use it only with
`provider: "claude"`:

`tool_choice`, `output_config` (format, effort), `cache_control`
(anywhere), `metadata`, `thinking: {type: "adaptive"}`, `mcp_servers`,
document blocks. Also never valid on current Claude models, on either
provider: `temperature`, `top_p`, `top_k`, a final assistant message
(prefill), `thinking: {type: "enabled"}`.

Keep this list in step with `check_request`.

## Naming

Lowercase, hyphenated, named for the request shape, not the notebook:
`basic-chat`, `weather-tools`, `long-system-prompt`. A preset shared by
two notebooks is fine; that is the point of a preset.

## Current presets

| Preset | Shape | Used by |
|---|---|---|
| `basic-chat` | short system prompt, one user turn | 99 scratch (planned) |
| `weather-time-tools` | two client tools (`get_weather`, `get_time`) and a question needing both | 05 |
