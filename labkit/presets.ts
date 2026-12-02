/**
 * presets.ts — `loadPreset(name, overrides)`: a request shape from a JSON file.
 *
 * Small changes go in a notebook's knobs cell. Larger request shapes (a long
 * system prompt, a set of tool definitions, a multi-turn conversation) live
 * in presets/<name>.json, so that changing behavior means swapping a file,
 * not editing code (PLAN.md §2).
 *
 * Merge rule, kept deliberately simple so it never surprises (documented in
 * docs/presets.md):
 *
 *   - start from the preset file
 *   - drop keys starting with "$" ("$comment", "$claudeOnly"): notes for
 *     the reader, not request fields
 *   - overrides win, key by key, at the top level only
 *   - arrays (`messages`, `tools`, `stop_sequences`) are REPLACED, never
 *     concatenated: an override of `tools` is the full tool list
 *
 * The result must have `model`, `max_tokens` and `messages`; anything less
 * throws here, with the preset's name, instead of as a 400 later.
 */

import type Anthropic from "@anthropic-ai/sdk";
import { REPO_ROOT } from "./client.ts";

/** A preset file's contents: any request fields, plus "$" notes. */
export type Preset = Record<string, unknown>;

/** Reads presets/<name>.json as is, notes included. */
export function readPreset(name: string): Preset {
  const path = `${REPO_ROOT}presets/${name}.json`;
  try {
    return JSON.parse(Deno.readTextFileSync(path));
  } catch (error) {
    if (error instanceof Deno.errors.NotFound) {
      throw new Error(`No preset "${name}" (looked for presets/${name}.json)`);
    }
    throw new Error(`presets/${name}.json is not valid JSON: ${error}`);
  }
}

/**
 * Loads a preset and merges overrides over it. Returns request params ready
 * for `call`, `stream` or the raw SDK.
 */
export function loadPreset(
  name: string,
  overrides: Partial<Anthropic.MessageCreateParamsNonStreaming> = {},
): Anthropic.MessageCreateParamsNonStreaming {
  const merged: Preset = {};
  for (const [key, value] of Object.entries(readPreset(name))) {
    if (!key.startsWith("$")) merged[key] = value;
  }
  Object.assign(merged, overrides);

  const missing = ["model", "max_tokens", "messages"].filter((k) =>
    !(k in merged)
  );
  if (missing.length) {
    throw new Error(
      `Preset "${name}" plus overrides is missing ${missing.join(", ")}. ` +
        `Pass them as overrides, e.g. loadPreset("${name}", { model, max_tokens }).`,
    );
  }
  return merged as unknown as Anthropic.MessageCreateParamsNonStreaming;
}
