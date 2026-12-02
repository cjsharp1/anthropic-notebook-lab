/**
 * mod.ts — everything a notebook imports from labkit, in one place.
 *
 * A notebook's setup cell is one line:
 *
 *   import { call, stream, run, session, show, loadPreset, modelFor } from "../labkit/mod.ts";
 *
 * "mod.ts" is Deno's convention for a folder's entry point, the way index.ts
 * is in Node. Each helper lives in its own small file, named for the one job
 * it does, so a reader who wants to know what `call` really does opens
 * trace.ts and finds it there (PLAN.md §2: helpers are thin and readable).
 *
 * The SDK itself is re-exported too, so a notebook uses the same pinned
 * version as labkit without repeating the version number.
 */

export { default as Anthropic } from "@anthropic-ai/sdk";
export { client, modelFor, resetClients, SDK_VERSION } from "./client.ts";
export { GuardError, type Provider } from "./providers.ts";
export { flush, show } from "./inspect.ts";
export { formatCost, summarizeUsage } from "./usage.ts";
export { call, messageText, run, session } from "./trace.ts";
export { stream } from "./stream.ts";
export { loadPreset } from "./presets.ts";
