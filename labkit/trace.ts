/**
 * trace.ts — `call`, `run` and `session`: make a request, see it, add it up.
 *
 * `call(params, { provider })` is `client.messages.create(params)` plus
 * observation, and nothing else (PLAN.md §3.2):
 *
 *   1. the provider guard checks the request (providers.ts)
 *   2. the request goes out through the real SDK client, unchanged
 *   3. the request, the response or error, and the priced usage render under
 *      the cell (inspect.ts)
 *   4. one line is appended to logs/<date>.jsonl (log.ts)
 *   5. the SDK's own `Message` comes back, untouched, so the reader's code
 *      works with real SDK types
 *
 * `run(name, fn)` groups every call and stream made inside `fn` into one
 * numbered timeline with a total, for multi-call work: tool loops, agents,
 * prompt comparisons. `session()` shows the running total for the kernel.
 *
 * No helper here changes a request. If labkit ever applies a default, it
 * must show it in the rendered request; today it applies none.
 *
 * Limitation, on purpose: the current run is one module-level variable, so
 * two `run`s awaited concurrently would share it. Notebooks run one at a
 * time; keeping it simple keeps it readable.
 */

import type Anthropic from "@anthropic-ai/sdk";
import { baseURLFor, client } from "./client.ts";
import { display, escapeHtml, renderCall, textHtml } from "./inspect.ts";
import { appendLog } from "./log.ts";
import { checkRequest, GuardError, type Provider } from "./providers.ts";
import { formatCost, summarizeUsage, type UsageSummary } from "./usage.ts";

/** Options for `call` and `stream`. */
export interface CallOptions {
  /** Where to send it. Required, so every cell says which provider it used. */
  provider: Provider;
  /** A short name for the timeline and the log ("first try", "turn 2"). */
  label?: string;
  /** Send to the local provider even if the guard objects. For demos only. */
  allowUnsupported?: boolean;
  /** Render nothing (still logged and counted). For tight loops. */
  quiet?: boolean;
  /** Start the request/response trees expanded. */
  open?: boolean;
}

/** What labkit remembers about each call, for timelines and totals. */
export interface CallRecord {
  index: number;
  label: string;
  kind: "call" | "stream";
  provider: Provider;
  model: string;
  stopReason: string | null;
  usage: UsageSummary | null;
  durationMs: number;
  error: string | null;
}

interface Run {
  name: string;
  calls: CallRecord[];
}

let currentRun: Run | null = null;
const sessionCalls: CallRecord[] = [];

/** The next call number: within the current run, else within the session. */
function nextIndex(): number {
  return (currentRun ? currentRun.calls.length : sessionCalls.length) + 1;
}

/** The title shown above a call: "#2 turn 2 · run: tool loop". */
export function callTitle(kind: "call" | "stream", label?: string): string {
  const name = label ?? kind;
  return `#${nextIndex()} ${name}${
    currentRun ? ` · run: ${currentRun.name}` : ""
  }`;
}

/** Adds a finished call to the current run and the session totals. */
export function recordCall(record: Omit<CallRecord, "index">): CallRecord {
  const full = { ...record, index: nextIndex() };
  currentRun?.calls.push(full);
  sessionCalls.push(full);
  return full;
}

/** The name of the run in progress, for the log. */
export function currentRunName(): string | null {
  return currentRun?.name ?? null;
}

/**
 * Runs the provider guard. Returns its warnings, or renders the refusal and
 * throws a GuardError.
 */
export async function guard(
  params: Anthropic.MessageCreateParams,
  options: CallOptions,
  title: string,
): Promise<string[]> {
  const { errors, warnings } = checkRequest(options.provider, params);
  if (errors.length === 0) return warnings;
  if (options.allowUnsupported) {
    return [
      ...warnings,
      ...errors.map((e) => `sent anyway (allowUnsupported): ${e}`),
    ];
  }
  const view = renderCall({
    title,
    provider: options.provider,
    baseURL: baseURLFor(options.provider),
    request: params,
    error: { type: "refused by labkit guard", message: errors.join(" | ") },
    durationMs: 0,
    warnings,
    open: true,
  });
  await display(view.html, view.text);
  throw new GuardError(errors);
}

/**
 * The fields worth showing from any error the SDK throws.
 *
 * SDK API errors carry the HTTP status, the error body
 * (`{type: "error", error: {type, message}}`) and the request id, which
 * is what Anthropic support asks for. Connection errors (Ollama not
 * running, no network) have only a message.
 */
export function describeError(error: unknown): {
  status?: number;
  type?: string;
  message: string;
  requestId?: string;
} {
  const e = error as {
    status?: number;
    error?: { error?: { type?: string; message?: string } };
    requestID?: string;
    message?: string;
  };
  return {
    status: e.status,
    type: e.error?.error?.type ?? (error as Error)?.name,
    message: e.error?.error?.message ?? e.message ?? String(error),
    requestId: e.requestID ?? undefined,
  };
}

/** The concatenated text blocks of a message. */
export function messageText(message: Anthropic.Message): string {
  return message.content
    .filter((block): block is Anthropic.TextBlock => block.type === "text")
    .map((block) => block.text)
    .join("");
}

/**
 * One non-streaming call, inspected and logged. Returns the SDK's Message.
 *
 * Errors are rendered and then rethrown unchanged, so `try/catch` in a
 * notebook sees the real SDK error class (`Anthropic.RateLimitError`...).
 */
export async function call(
  params: Anthropic.MessageCreateParamsNonStreaming,
  options: CallOptions,
): Promise<Anthropic.Message> {
  const title = callTitle("call", options.label);
  const warnings = await guard(params, options, title);
  const started = performance.now();

  try {
    const message = await client(options.provider).messages.create(params);
    const durationMs = performance.now() - started;
    const usage = summarizeUsage(
      message.usage,
      message.model,
      options.provider,
    );

    recordCall({
      label: options.label ?? "call",
      kind: "call",
      provider: options.provider,
      model: message.model,
      stopReason: message.stop_reason,
      usage,
      durationMs,
      error: null,
    });
    appendLog({
      ts: new Date().toISOString(),
      provider: options.provider,
      run: currentRunName(),
      label: options.label ?? null,
      kind: "call",
      request: params,
      response: message,
      usage,
      durationMs,
    });
    if (!options.quiet) {
      const view = renderCall({
        title,
        provider: options.provider,
        baseURL: baseURLFor(options.provider),
        request: params,
        response: message,
        usage,
        stopReason: message.stop_reason,
        durationMs,
        warnings,
        extraHtml: textHtml(messageText(message)),
        open: options.open,
      });
      await display(view.html, view.text);
    }
    return message;
  } catch (error) {
    const durationMs = performance.now() - started;
    const described = describeError(error);
    recordCall({
      label: options.label ?? "call",
      kind: "call",
      provider: options.provider,
      model: params.model,
      stopReason: null,
      usage: null,
      durationMs,
      error: described.message,
    });
    appendLog({
      ts: new Date().toISOString(),
      provider: options.provider,
      run: currentRunName(),
      label: options.label ?? null,
      kind: "call",
      request: params,
      error: described,
      durationMs,
    });
    if (!options.quiet) {
      const view = renderCall({
        title,
        provider: options.provider,
        baseURL: baseURLFor(options.provider),
        request: params,
        error: described,
        durationMs,
        warnings,
        open: true,
      });
      await display(view.html, view.text);
    }
    throw error;
  }
}

/** Totals for a list of calls. */
function totals(calls: CallRecord[]) {
  let input = 0, output = 0, cacheWrite = 0, cacheRead = 0, cost = 0;
  let unpriced = false;
  for (const c of calls) {
    if (!c.usage) continue;
    input += c.usage.input;
    output += c.usage.output;
    cacheWrite += c.usage.cacheWrite5m + c.usage.cacheWrite1h;
    cacheRead += c.usage.cacheRead;
    if (c.usage.cost === null) unpriced = true;
    else cost += c.usage.cost;
  }
  return { input, output, cacheWrite, cacheRead, cost, unpriced };
}

/** A table of calls with a total row, as HTML and text. */
function timeline(title: string, calls: CallRecord[], note = ""): {
  html: string;
  text: string;
} {
  const t = totals(calls);
  const row = (c: CallRecord, i: number) =>
    `<tr><td>${i + 1}</td><td>${
      escapeHtml(c.label)
    } <span class="dim">${c.provider} · ${escapeHtml(c.model)}</span></td><td>${
      c.error
        ? `<span class="tag bad">error</span>`
        : escapeHtml(c.stopReason ?? "")
    }</td>` +
    `<td>${c.usage?.input ?? ""}</td><td>${c.usage?.output ?? ""}</td><td>${
      c.usage ? c.usage.cacheWrite5m + c.usage.cacheWrite1h : ""
    }</td><td>${c.usage?.cacheRead ?? ""}</td><td>${
      c.usage ? formatCost(c.usage.cost) : ""
    }</td><td>${Math.round(c.durationMs)}</td></tr>`;
  const totalCost = formatCost(t.cost) + (t.unpriced ? " + unpriced" : "");
  const html =
    `<div class="lk"><div><b>${escapeHtml(title)}</b> <span class="dim">${
      escapeHtml(note)
    }</span></div><table><tr><th>#</th><th>call</th><th>stop</th><th>in</th><th>out</th>` +
    `<th>cache w</th><th>cache r</th><th>cost</th><th>ms</th></tr>${
      calls.map(row).join("")
    }<tr><td></td><td><b>total (${calls.length} calls)</b></td><td></td><td>${t.input}</td><td>${t.output}</td>` +
    `<td>${t.cacheWrite}</td><td>${t.cacheRead}</td><td><b>${totalCost}</b></td><td></td></tr></table></div>`;
  const text =
    `${title}: ${calls.length} calls · in ${t.input} · out ${t.output} · ` +
    `cache w ${t.cacheWrite} · cache r ${t.cacheRead} · ${totalCost}`;
  return { html, text };
}

/**
 * Groups every call and stream inside `fn` into one numbered timeline with
 * a total cost, rendered when `fn` finishes (or fails). Returns what `fn`
 * returns.
 */
export async function run<T>(name: string, fn: () => Promise<T>): Promise<T> {
  if (currentRun) {
    throw new Error(`run("${name}") started inside run("${currentRun.name}")`);
  }
  currentRun = { name, calls: [] };
  const finished = currentRun;
  try {
    const result = await fn();
    const view = timeline(`run: ${name}`, finished.calls);
    await display(view.html, view.text);
    return result;
  } catch (error) {
    const view = timeline(
      `run: ${name}`,
      finished.calls,
      "(stopped by an error)",
    );
    await display(view.html, view.text);
    throw error;
  } finally {
    currentRun = null;
  }
}

/**
 * Shows every call made since the kernel started, with totals, and returns
 * the totals. Restarting the kernel resets it; logs/ keeps the history.
 */
export async function session(): Promise<
  ReturnType<typeof totals> & { calls: number }
> {
  const view = timeline("session", sessionCalls, "since the kernel started");
  await display(view.html, view.text);
  return { ...totals(sessionCalls), calls: sessionCalls.length };
}
