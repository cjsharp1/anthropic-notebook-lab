/**
 * stream.ts — `stream(params, { provider })`: a streaming call, shown live.
 *
 * Streaming sends the response as server-sent events instead of one JSON
 * body. The order is fixed, and it is what notebook 03 teaches (DVF-2.1,
 * DVF-2.4):
 *
 *   message_start
 *   content_block_start → content_block_delta × n → content_block_stop
 *     (once per content block: text, thinking, tool_use...)
 *   message_delta   (stop_reason and final output token count arrive HERE)
 *   message_stop
 *
 * The classic bug is reading `stop_reason` or usage from `message_start`,
 * where they are still empty, or never handling `message_delta` at all.
 *
 * This helper uses the SDK's `client.messages.stream(params)` and its
 * `finalMessage()`, exactly as a reader would. While events arrive it
 * updates one display in place with the text so far; when the stream ends it
 * replaces that with the full view: summary, text, a compact list of the
 * events in order, the request and the final message. Step 0 verified the
 * event sequence is identical on Claude and Ollama.
 *
 * The rendered request shows `stream: true`. The reader did not write that
 * field: `messages.stream()` adds it, and labkit shows it because no change
 * to a request may be hidden (PLAN.md §5).
 */

import type Anthropic from "@anthropic-ai/sdk";
import { baseURLFor, client } from "./client.ts";
import {
  display,
  escapeHtml,
  inNotebook,
  newDisplayId,
  renderCall,
  textHtml,
  updateDisplay,
} from "./inspect.ts";
import { appendLog } from "./log.ts";
import {
  type CallOptions,
  callTitle,
  currentRunName,
  describeError,
  guard,
  recordCall,
} from "./trace.ts";
import { summarizeUsage } from "./usage.ts";

/** Options for `stream`: everything `call` takes, plus an event hook. */
export interface StreamOptions extends CallOptions {
  /** Called with every raw event as it arrives, before labkit handles it. */
  onEvent?: (event: Anthropic.MessageStreamEvent) => void;
}

/** How often the live display refreshes. Faster only adds flicker. */
const LIVE_UPDATE_MS = 120;

/** An event's name, with its block or delta type: "content_block_delta:text_delta". */
export function eventName(event: Anthropic.MessageStreamEvent): string {
  if (event.type === "content_block_start") {
    return `${event.type}:${event.content_block.type}`;
  }
  if (event.type === "content_block_delta") {
    return `${event.type}:${event.delta.type}`;
  }
  return event.type;
}

/**
 * Collapses runs of the same event: twelve text deltas in a row become one
 * entry "×12". The order, which is the lesson, is kept.
 */
export function compactEvents(names: string[]): string[] {
  const out: string[] = [];
  let previous = "";
  let count = 0;
  const flush = () => {
    if (count) out.push(count > 1 ? `${previous} ×${count}` : previous);
  };
  for (const name of names) {
    if (name === previous) {
      count += 1;
      continue;
    }
    flush();
    previous = name;
    count = 1;
  }
  flush();
  return out;
}

function eventsHtml(names: string[]): string {
  const items = compactEvents(names).map((e) => `<div>${escapeHtml(e)}</div>`)
    .join("");
  return `<details><summary><b>events</b> <span class="dim">(${names.length}, in order)</span></summary>${items}</details>`;
}

/**
 * A streaming call, shown live, inspected and logged. Returns the final
 * Message (the SDK's own `finalMessage()`).
 */
export async function stream(
  params: Anthropic.MessageCreateParamsNonStreaming,
  options: StreamOptions,
): Promise<Anthropic.Message> {
  const title = callTitle("stream", options.label);
  const warnings = await guard(params, options, title);
  const shownRequest = { ...params, stream: true };
  const displayId = newDisplayId();
  const live = !options.quiet;

  const names: string[] = [];
  let text = "";
  let lastUpdate = 0;
  if (live) {
    await display(
      `<div class="lk"><b>${
        escapeHtml(title)
      }</b> <span class="dim">streaming…</span></div>`,
      `${title} streaming…`,
      displayId,
    );
  }

  const started = performance.now();
  try {
    const messageStream = client(options.provider).messages.stream(params);
    for await (const event of messageStream) {
      options.onEvent?.(event);
      names.push(eventName(event));
      if (
        event.type === "content_block_delta" &&
        event.delta.type === "text_delta"
      ) {
        text += event.delta.text;
        const now = performance.now();
        if (live && now - lastUpdate > LIVE_UPDATE_MS) {
          lastUpdate = now;
          await updateDisplay(
            `<div class="lk"><b>${
              escapeHtml(title)
            }</b> <span class="dim">streaming… ${names.length} events</span>${
              textHtml(text)
            }</div>`,
            text,
            displayId,
          );
        }
      }
    }
    const message = await messageStream.finalMessage();
    const durationMs = performance.now() - started;
    const usage = summarizeUsage(
      message.usage,
      message.model,
      options.provider,
    );

    recordCall({
      label: options.label ?? "stream",
      kind: "stream",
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
      kind: "stream",
      request: shownRequest,
      response: { message, events: compactEvents(names) },
      usage,
      durationMs,
    });
    if (live) {
      const view = renderCall({
        title,
        provider: options.provider,
        baseURL: baseURLFor(options.provider),
        request: shownRequest,
        response: message,
        usage,
        stopReason: message.stop_reason,
        durationMs,
        warnings: [
          ...warnings,
          "`stream: true` was added by messages.stream()",
        ],
        extraHtml: textHtml(text) + eventsHtml(names),
        open: options.open,
      });
      await updateDisplay(view.html, view.text, displayId);
      if (!inNotebook()) console.log(view.text);
    }
    return message;
  } catch (error) {
    // A stream can fail after some text has arrived (a dropped connection, an
    // overloaded error mid-flight). Show what arrived before the failure.
    const durationMs = performance.now() - started;
    const described = describeError(error);
    recordCall({
      label: options.label ?? "stream",
      kind: "stream",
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
      kind: "stream",
      request: shownRequest,
      error: { ...described, partialText: text, events: compactEvents(names) },
      durationMs,
    });
    if (live) {
      const view = renderCall({
        title,
        provider: options.provider,
        baseURL: baseURLFor(options.provider),
        request: shownRequest,
        error: described,
        durationMs,
        warnings,
        extraHtml: (text ? textHtml(text) : "") + eventsHtml(names),
        open: true,
      });
      await updateDisplay(view.html, view.text, displayId);
      if (!inNotebook()) console.log(view.text);
    }
    throw error;
  }
}
