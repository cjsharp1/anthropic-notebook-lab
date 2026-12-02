/**
 * usage.ts — turns a response's token counts into named numbers and dollars.
 *
 * Every response carries a `usage` object: fresh input, output, cache writes
 * (split by 5-minute and 1-hour TTL) and cache reads. Each is billed at a
 * different rate, and which one dominates is what the cost questions on the
 * exam are about (DVF-5.3). This module names them and prices them.
 *
 * Started from anthropic-chat-lab's server/usage.ts, with three changes:
 * prices re-checked (chat-lab's Sonnet 5.5 cache-read rate is out of date),
 * 1-hour cache writes priced separately, and Haiku 5.5's higher tier above
 * 100K prompt tokens.
 *
 * Prices are hard-coded and WILL go out of date. They are for seeing costs
 * while learning, not for billing. Checked 2026-12-02 against
 * https://platform.claude.com/docs/en/about-claude/pricing (PLAN.md §11 D4).
 *
 * Local (Ollama) calls cost $0.00 and their token counts are approximate,
 * from the local model's own tokenizer. The summary says so instead of
 * pricing them like Claude.
 */

import type Anthropic from "@anthropic-ai/sdk";
import type { Provider } from "./providers.ts";

/** The date the price table was checked. Shown next to every cost. */
export const PRICES_CHECKED = "2026-12-02";

/** US dollars per million tokens. */
interface Rates {
  input: number;
  write5m: number;
  write1h: number;
  cacheRead: number;
  output: number;
}

/** Shorthand for the table below: input, 5m write, 1h write, read, output. */
function rates(
  input: number,
  write5m: number,
  write1h: number,
  cacheRead: number,
  output: number,
): Rates {
  return { input, write5m, write1h, cacheRead, output };
}

/**
 * Model ID → rates. Mythos shares Fable's prices. The cache multipliers vary
 * by model (cache reads are 0.025x input on Fable 5.x, 0.05x on Opus and
 * Sonnet 5.5, 0.1x on the rest), which is why each row lists every rate
 * instead of deriving them from the input price.
 */
export const PRICES: Record<string, Rates> = {
  "claude-fable-5-2": rates(8, 10, 16, 0.2, 40),
  "claude-fable-5-1": rates(10, 12.5, 20, 0.25, 50),
  "claude-fable-5": rates(10, 12.5, 20, 1, 50),
  "claude-mythos-5-2": rates(8, 10, 16, 0.2, 40),
  "claude-mythos-5-1": rates(10, 12.5, 20, 0.25, 50),
  "claude-mythos-5": rates(10, 12.5, 20, 1, 50),
  "claude-opus-5-5": rates(4, 5, 8, 0.2, 20),
  "claude-opus-5": rates(5, 6.25, 10, 0.5, 25),
  "claude-opus-4-8": rates(5, 6.25, 10, 0.5, 25),
  "claude-opus-4-7": rates(5, 6.25, 10, 0.5, 25),
  "claude-opus-4-6": rates(5, 6.25, 10, 0.5, 25),
  "claude-sonnet-5-5": rates(2, 2.5, 4, 0.1, 10),
  "claude-sonnet-5": rates(2, 2.5, 4, 0.2, 10),
  "claude-sonnet-4-6": rates(3, 3.75, 6, 0.3, 15),
  "claude-haiku-5-5": rates(0.1, 0.125, 0.2, 0.01, 0.5),
  "claude-haiku-4-5-20251001": rates(1, 1.25, 2, 0.1, 5),
};

/**
 * Haiku 5.5 bills every token at a higher rate once the prompt (all input,
 * cached or not) passes 100K tokens. The only current model with a tier.
 */
const HAIKU_55_LONG = rates(0.5, 0.625, 1, 0.05, 2.5);
const HAIKU_55_TIER_TOKENS = 100_000;

/** A named, priced view of one response's usage. */
export interface UsageSummary {
  provider: Provider;
  model: string;
  /** Fresh input tokens, billed at the full input rate. */
  input: number;
  /** Generated tokens, thinking included. Usually the priciest line. */
  output: number;
  /** Tokens written to the cache with a 5-minute TTL. */
  cacheWrite5m: number;
  /** Tokens written to the cache with a 1-hour TTL. */
  cacheWrite1h: number;
  /** Input served from the cache. */
  cacheRead: number;
  /** Every input token, however it was billed. */
  totalInput: number;
  /** Dollars, or null when the model is not in the price table. */
  cost: number | null;
  /** Caveats to show next to the numbers (approximate counts, etc.). */
  notes: string[];
}

/**
 * Reads a response's usage and prices it.
 *
 * `batch: true` applies the Batch API's flat 50% discount.
 */
export function summarizeUsage(
  usage: Anthropic.Usage,
  model: string,
  provider: Provider,
  options: { batch?: boolean } = {},
): UsageSummary {
  const input = usage.input_tokens;
  const output = usage.output_tokens;
  const cacheRead = usage.cache_read_input_tokens ?? 0;
  // Newer responses split cache writes by TTL. When the split is missing,
  // every write is the default 5-minute kind.
  const split = usage.cache_creation;
  const cacheWrite5m = split?.ephemeral_5m_input_tokens ??
    usage.cache_creation_input_tokens ?? 0;
  const cacheWrite1h = split?.ephemeral_1h_input_tokens ?? 0;
  const totalInput = input + cacheRead + cacheWrite5m + cacheWrite1h;
  const notes: string[] = [];

  if (provider === "local") {
    notes.push("token counts approximate (local tokenizer)");
    if (cacheRead > 0) {
      notes.push("cache read = Ollama KV cache, not prompt caching");
    }
    return {
      provider,
      model,
      input,
      output,
      cacheWrite5m,
      cacheWrite1h,
      cacheRead,
      totalInput,
      cost: 0,
      notes,
    };
  }

  let rate: Rates | undefined = PRICES[model];
  if (model === "claude-haiku-5-5" && totalInput > HAIKU_55_TIER_TOKENS) {
    rate = HAIKU_55_LONG;
    notes.push("Haiku 5.5 long-prompt tier (>100K input)");
  }

  let cost: number | null = null;
  if (rate) {
    cost = (input * rate.input + output * rate.output +
      cacheWrite5m * rate.write5m + cacheWrite1h * rate.write1h +
      cacheRead * rate.cacheRead) / 1_000_000;
    if (options.batch) {
      cost /= 2;
      notes.push("batch: 50% off");
    }
    // US-only inference costs 1.1x (`inference_geo: "us"`).
    const loose = usage as unknown as Record<string, unknown>;
    if (loose.inference_geo === "us") {
      cost *= 1.1;
      notes.push("US-only inference: 1.1x");
    }
    if (loose.speed && loose.speed !== "standard") {
      notes.push(`speed "${loose.speed}": premium not included`);
    }
  } else {
    // Not $0.00, which would read as "free". Say it is not priced.
    notes.push(`${model} is not in the price table`);
  }

  return {
    provider,
    model,
    input,
    output,
    cacheWrite5m,
    cacheWrite1h,
    cacheRead,
    totalInput,
    cost,
    notes,
  };
}

/**
 * Formats dollars for display.
 *
 * A Haiku call costs millionths of a dollar, which "$0.00" or even "$0.0000"
 * hides completely. So the precision grows as the amount shrinks.
 */
export function formatCost(dollars: number | null): string {
  if (dollars === null) return "unpriced";
  if (dollars === 0) return "$0.00";
  if (dollars < 0.01) return `$${dollars.toFixed(6)}`;
  if (dollars < 1) return `$${dollars.toFixed(4)}`;
  return `$${dollars.toFixed(2)}`;
}
