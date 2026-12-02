/**
 * providers.ts — the two providers the lab talks to, and the guard that stops
 * a local run from teaching the wrong lesson.
 *
 * The lab sends the same Messages API request either to Claude or to a local
 * model in Ollama, which serves a subset of the same API at /v1/messages
 * (PLAN.md §2). That makes local runs free practice. The danger is what
 * Ollama does with features it does not support: step 0 found it silently
 * ACCEPTS and IGNORES most of them (`tool_choice`, `output_config`,
 * `cache_control`, PDFs...), and happily accepts requests that Claude
 * rejects (sampling parameters, prefill, `budget_tokens` thinking).
 * PLAN.md §11 D7.
 *
 * A silent no-op teaches that the feature does nothing, or that the request
 * is fine. So before anything goes to the local provider, `checkRequest`
 * looks at its fields and refuses, with a message that says what Claude
 * would do instead. On the Claude provider it checks nothing: Claude's own
 * 400s are the lesson there, and labkit shows them as they arrive.
 *
 * The guard is keyed on request fields, not on which notebook is running,
 * so a reader experimenting in the scratch notebook gets the same protection.
 */

import type Anthropic from "@anthropic-ai/sdk";

/** Where a request goes. A knob in every notebook. */
export type Provider = "claude" | "local";

/**
 * Default model per provider and job. The cheapest that shows each concept.
 *
 * - Claude: Haiku 5.5. Cheapest current model, and its 512-token cache
 *   minimum keeps caching demos small (PLAN.md §6.2).
 * - Local text and tools: llama3.2:3b. It does not think, so a small
 *   `max_tokens` is not used up before it answers.
 * - Local vision: qwen3.5:4b reads images; llama3.2:3b is text only.
 *
 * Local names can be overridden in .env (LOCAL_MODEL, LOCAL_VISION_MODEL);
 * client.ts applies those.
 */
export const DEFAULT_MODELS = {
  claude: { text: "claude-haiku-5-5", vision: "claude-haiku-5-5" },
  local: { text: "llama3.2:3b", vision: "qwen3.5:4b" },
} as const;

/** Claude's public API. Pinned on purpose: see client.ts. */
export const CLAUDE_BASE_URL = "https://api.anthropic.com";

/** Where Ollama listens unless .env says otherwise. */
export const DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434";

/**
 * Claude models that still accept prefill and `thinking.budget_tokens`.
 * Everything newer rejects both with a 400 (PLAN.md §11 D5). Used to word
 * the guard's message, since a local run has no Claude model to ask.
 */
const LEGACY_CLAUDE_MODELS = [
  "claude-haiku-4-5-20251001",
  "claude-opus-4-5-20251101",
];

/** What the guard found. Errors stop the request; warnings are shown. */
export interface GuardResult {
  errors: string[];
  warnings: string[];
}

/** Thrown when the guard refuses a request. The message lists every reason. */
export class GuardError extends Error {
  constructor(public readonly reasons: string[]) {
    super(
      "labkit refused to send this request to the local provider:\n" +
        reasons.map((reason) => `  - ${reason}`).join("\n") +
        '\n\nSwitch the provider knob to "claude", or pass ' +
        "{ allowUnsupported: true } to send it anyway and watch Ollama " +
        "ignore it.",
    );
    this.name = "GuardError";
  }
}

/** True when any content block anywhere in the request carries cache_control. */
function hasCacheControl(params: Anthropic.MessageCreateParams): boolean {
  const blocks: unknown[] = [];
  if (Array.isArray(params.system)) blocks.push(...params.system);
  for (const message of params.messages) {
    if (Array.isArray(message.content)) blocks.push(...message.content);
  }
  if (params.tools) blocks.push(...params.tools);
  return blocks.some((block) =>
    typeof block === "object" && block !== null && "cache_control" in block &&
    (block as { cache_control?: unknown }).cache_control != null
  );
}

/** The content block types used anywhere in the request's messages. */
function blockTypes(params: Anthropic.MessageCreateParams): Set<string> {
  const types = new Set<string>();
  for (const message of params.messages) {
    if (typeof message.content === "string") continue;
    for (const block of message.content) types.add(block.type);
  }
  return types;
}

/**
 * Checks a request against what the provider really does with it.
 *
 * Returns errors (refuse) and warnings (send, but say so). For the Claude
 * provider both lists are empty: the API answers for itself.
 */
export function checkRequest(
  provider: Provider,
  params: Anthropic.MessageCreateParams,
): GuardResult {
  const errors: string[] = [];
  const warnings: string[] = [];
  if (provider === "claude") return { errors, warnings };

  // Fields that are not in every SDK type version are read loosely.
  const loose = params as unknown as Record<string, unknown>;

  // --- Requests Claude would reject, which Ollama accepts ---------------
  for (const field of ["temperature", "top_p", "top_k"]) {
    if (field in loose) {
      errors.push(
        `\`${field}\`: Claude rejects it with a 400 ("Extra inputs are not ` +
          `permitted"). API version 2026-10-21 removed sampling parameters.`,
      );
    }
  }
  const last = params.messages.at(-1);
  if (last?.role === "assistant") {
    errors.push(
      "prefill (the last message is from the assistant): Claude 4.6 and " +
        "later reject it with a 400. Use structured outputs or the system " +
        `prompt. Only ${LEGACY_CLAUDE_MODELS.join(", ")} still accept it.`,
    );
  }
  if (params.thinking?.type === "enabled") {
    errors.push(
      '`thinking: {type: "enabled", budget_tokens}`: a 400 on Claude 4.7+ ' +
        'and every 5.x model. Use `{type: "adaptive"}` and ' +
        "`output_config.effort`.",
    );
  }

  // --- Features Ollama silently ignores ---------------------------------
  if (params.tool_choice) {
    errors.push(
      "`tool_choice`: Ollama ignores every mode (auto, any, tool, none).",
    );
  }
  if ("output_config" in loose) {
    errors.push(
      "`output_config` (structured output format, effort): Ollama ignores " +
        "it and returns free text.",
    );
  }
  if (hasCacheControl(params) || "cache_control" in loose) {
    errors.push(
      "`cache_control`: Ollama has no prompt caching. (Its own KV cache " +
        "can still report cache-read tokens; that is not prompt caching.)",
    );
  }
  if (params.metadata) errors.push("`metadata`: Ollama ignores it.");
  if (params.thinking?.type === "adaptive") {
    errors.push('`thinking: {type: "adaptive"}`: no effect on Ollama.');
  }
  if ("mcp_servers" in loose) {
    errors.push("`mcp_servers` (MCP connector): Claude API only.");
  }
  const types = blockTypes(params);
  if (types.has("document")) {
    errors.push(
      "document blocks (PDFs, citations): Ollama ignores PDFs and fails to " +
        "parse citations.",
    );
  }

  // --- Sent, but the answer differs from Claude's -----------------------
  if (params.stop_sequences?.length) {
    warnings.push(
      '`stop_sequences`: Ollama stops, but reports `stop_reason: "end_turn"` ' +
        'where Claude reports `"stop_sequence"`.',
    );
  }
  if (types.has("image") && !/qwen|llava|vision|gemma3/i.test(params.model)) {
    warnings.push(
      `image blocks: ${params.model} may be text only (llama3.2:3b returns ` +
        "a 400). Use the vision model, qwen3.5:4b.",
    );
  }
  if (/qwen/i.test(params.model) && !params.thinking) {
    warnings.push(
      "qwen models think by default and can use up a small `max_tokens` " +
        'before answering. Add `thinking: {type: "disabled"}`.',
    );
  }

  return { errors, warnings };
}
