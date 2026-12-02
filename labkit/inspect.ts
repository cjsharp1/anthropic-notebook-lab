/**
 * inspect.ts — renders requests, responses and usage as HTML under a cell.
 *
 * This is the "see behind the scenes" half of the lab (PLAN.md §1). Every
 * call made through labkit shows, under the cell that made it:
 *
 *   - a one-line summary: provider, model, stop_reason, tokens, cost, time
 *   - the request as sent, as a collapsible JSON tree
 *   - the response (or the error), as a collapsible JSON tree
 *
 * The summary line is the part to read first. The trees are there when the
 * summary raises a question ("why max_tokens?", "where did the cache read
 * come from?").
 *
 * Rendering goes through the Deno kernel's display API: `Deno.jupyter`
 * broadcasts a Jupyter `display_data` message with an HTML body, and
 * `update_display_data` with the same display_id replaces it in place,
 * which is how streamed text appears live (verified in step 0, PLAN.md §11
 * D2). Outside a notebook (`deno run`), the same functions print a plain
 * text summary instead, so labkit can be exercised from a script.
 *
 * Styling uses only semi-transparent grays and inherited text color, so it
 * reads in light and dark editor themes alike.
 */

import { formatCost, PRICES_CHECKED, type UsageSummary } from "./usage.ts";

// ---------------------------------------------------------------------------
// Display plumbing
// ---------------------------------------------------------------------------

/** The part of the kernel's Deno.jupyter API labkit uses. */
interface JupyterApi {
  broadcast(
    msgType: string,
    content: Record<string, unknown>,
  ): Promise<void>;
}

/**
 * The kernel's display API, or undefined outside a notebook. Read through a
 * narrow interface because Deno.jupyter is not in the stable type library.
 *
 * Outside the kernel, merely reading `Deno.jupyter` throws ("only available
 * in `deno jupyter` subcommand") instead of returning undefined, hence the
 * try/catch. Checked once and remembered.
 */
let kernelApi: JupyterApi | undefined | null = null;
function jupyter(): JupyterApi | undefined {
  if (kernelApi !== null) return kernelApi;
  try {
    kernelApi = (Deno as unknown as { jupyter?: JupyterApi }).jupyter;
  } catch {
    kernelApi = undefined;
  }
  return kernelApi;
}

/**
 * Waits for the kernel to deliver what this cell printed. End every cell that
 * uses console.log with `await flush();`.
 *
 * Why (PLAN.md §11, step 4 decisions): the Deno kernel can report a cell as
 * finished before it has sent that cell's console output, and Jupyter
 * clients drop output that arrives after "finished". Measured with nbclient:
 * a cell printing 30 lines delivered 5 to 13 of them; 400 long lines with a
 * 20 ms wait, 172 to 339. With a 100 ms wait, every line arrived in every
 * run. labkit's own HTML output is awaited and never affected; plain
 * console.log at the end of a cell is.
 */
export async function flush(ms = 100): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, ms));
}

/** True when running inside the Deno Jupyter kernel. */
export function inNotebook(): boolean {
  return jupyter() !== undefined;
}

let displayCounter = 0;

/** A fresh display id, for output that will be updated in place. */
export function newDisplayId(): string {
  displayCounter += 1;
  return `labkit-${Date.now()}-${displayCounter}`;
}

/**
 * Shows HTML under the current cell. With a displayId, the output can later
 * be replaced by `updateDisplay`. `text` is what a plain-text viewer (or a
 * script run outside the kernel) shows instead.
 */
export async function display(
  html: string,
  text: string,
  displayId?: string,
): Promise<void> {
  const kernel = jupyter();
  if (!kernel) {
    console.log(text);
    return;
  }
  await kernel.broadcast("display_data", {
    data: { "text/html": STYLE + html, "text/plain": text },
    metadata: {},
    transient: displayId ? { display_id: displayId } : {},
  });
}

/** Replaces an output shown earlier with the same displayId. */
export async function updateDisplay(
  html: string,
  text: string,
  displayId: string,
): Promise<void> {
  const kernel = jupyter();
  if (!kernel) return; // a script gets only the final output
  await kernel.broadcast("update_display_data", {
    data: { "text/html": STYLE + html, "text/plain": text },
    metadata: {},
    transient: { display_id: displayId },
  });
}

// ---------------------------------------------------------------------------
// HTML building blocks
// ---------------------------------------------------------------------------

const STYLE = `<style>
.lk{font:12px/1.45 ui-monospace,SFMono-Regular,Consolas,monospace;margin:4px 0}
.lk details{margin-left:14px}
.lk summary{cursor:pointer;margin-left:-14px}
.lk .k{opacity:.7}
.lk .s{white-space:pre-wrap;word-break:break-word}
.lk .dim{opacity:.6}
.lk .line{padding:4px 8px;border:1px solid rgba(127,127,127,.35);border-radius:4px}
.lk .tag{display:inline-block;padding:0 6px;border-radius:3px;background:rgba(127,127,127,.18);margin-right:6px}
.lk .bad{background:rgba(220,60,60,.25)}
.lk .warn{background:rgba(230,160,30,.25)}
.lk .good{background:rgba(60,170,90,.22)}
.lk .text{white-space:pre-wrap;padding:6px 8px;border-left:3px solid rgba(127,127,127,.4);margin:6px 0;font-family:inherit}
.lk table{border-collapse:collapse}
.lk td,.lk th{padding:2px 8px;border-bottom:1px solid rgba(127,127,127,.25);text-align:right}
.lk td:nth-child(2),.lk th:nth-child(2){text-align:left}
</style>`;

/** Escapes text for HTML. Every string from a request or response goes through this. */
export function escapeHtml(text: string): string {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

/** Strings longer than this are cut in the tree (base64 images, big documents). */
const MAX_STRING = 400;

/**
 * A value as a collapsible tree. Objects and arrays nested deeper than
 * `openDepth` start collapsed. Long strings are shortened, with their full
 * length shown, so a base64 image does not fill the screen.
 */
export function jsonTree(value: unknown, openDepth = 1, depth = 0): string {
  if (value === null || typeof value !== "object") {
    if (typeof value === "string" && value.length > MAX_STRING) {
      return `<span class="s">"${
        escapeHtml(value.slice(0, MAX_STRING))
      }…"</span>` +
        ` <span class="dim">(${value.length} chars)</span>`;
    }
    if (typeof value === "string") {
      return `<span class="s">${escapeHtml(JSON.stringify(value))}</span>`;
    }
    return escapeHtml(String(value));
  }
  const entries = Array.isArray(value)
    ? value.map((item, i) => [String(i), item] as const)
    : Object.entries(value as Record<string, unknown>);
  const brackets = Array.isArray(value) ? ["[", "]"] : ["{", "}"];
  if (entries.length === 0) return brackets.join("");
  const rows = entries.map(([key, item]) =>
    `<div><span class="k">${escapeHtml(key)}:</span> ${
      jsonTree(item, openDepth, depth + 1)
    }</div>`
  ).join("");
  const label = Array.isArray(value)
    ? `[${entries.length}]`
    : `{${entries.length} keys}`;
  return `<details${
    depth < openDepth ? " open" : ""
  }><summary class="dim">${label}</summary>${rows}</details>`;
}

/** A tree with a heading, collapsed or open. */
function section(title: string, value: unknown, open: boolean): string {
  return `<details${open ? " open" : ""}><summary><b>${
    escapeHtml(title)
  }</b></summary>${jsonTree(value, 1)}</details>`;
}

// ---------------------------------------------------------------------------
// Summary line and full call rendering
// ---------------------------------------------------------------------------

/** stop_reason values that mean "look at this". */
const ATTENTION_STOPS = new Set([
  "max_tokens",
  "refusal",
  "model_context_window_exceeded",
  "pause_turn",
]);

/** The one-line summary, as HTML and as plain text. */
export function summaryLine(
  usage: UsageSummary,
  stopReason: string | null | undefined,
  durationMs: number,
): { html: string; text: string } {
  const provider = usage.provider === "claude" ? "claude" : "local";
  const stop = stopReason ?? "?";
  const stopClass = ATTENTION_STOPS.has(stop) ? "warn" : "good";
  const parts = [
    `in ${usage.input}`,
    `out ${usage.output}`,
    `cache write ${usage.cacheWrite5m + usage.cacheWrite1h}` +
    (usage.cacheWrite1h ? ` (1h: ${usage.cacheWrite1h})` : ""),
    `cache read ${usage.cacheRead}`,
  ];
  const cost = usage.provider === "local"
    ? "$0.00 (local)"
    : `${
      formatCost(usage.cost)
    } <span class="dim">(prices ${PRICES_CHECKED})</span>`;
  const notes = usage.notes.length
    ? ` <span class="dim">· ${escapeHtml(usage.notes.join(" · "))}</span>`
    : "";
  const html = `<div class="line"><span class="tag">${provider}</span>` +
    `<span class="tag">${escapeHtml(usage.model)}</span>` +
    `<span class="tag ${stopClass}">stop: ${escapeHtml(stop)}</span>` +
    `${parts.join(" · ")} · <b>${cost}</b> · ${
      Math.round(durationMs)
    } ms${notes}</div>`;
  const text = `[${provider}] ${usage.model} · stop: ${stop} · ${
    parts.join(" · ")
  } · ${
    usage.provider === "local" ? "$0.00 (local)" : formatCost(usage.cost)
  } · ${Math.round(durationMs)} ms${
    usage.notes.length ? " · " + usage.notes.join(" · ") : ""
  }`;
  return { html, text };
}

/** Everything needed to render one call. */
export interface CallView {
  title: string;
  provider: string;
  baseURL: string;
  request: unknown;
  response?: unknown;
  error?: {
    status?: number;
    type?: string;
    message: string;
    requestId?: string;
  };
  usage?: UsageSummary;
  stopReason?: string | null;
  durationMs: number;
  warnings: string[];
  /** Extra HTML between the summary and the trees (streamed text, events). */
  extraHtml?: string;
  /** Start the request/response trees open. */
  open?: boolean;
}

/** Renders one call as HTML and plain text. */
export function renderCall(view: CallView): { html: string; text: string } {
  const lines: string[] = [];
  const textLines: string[] = [view.title];

  if (view.usage) {
    const summary = summaryLine(view.usage, view.stopReason, view.durationMs);
    lines.push(summary.html);
    textLines.push(summary.text);
  }
  if (view.error) {
    const e = view.error;
    const head = [e.status, e.type].filter(Boolean).join(" ");
    lines.push(
      `<div class="line"><span class="tag bad">error${
        head ? " " + escapeHtml(head) : ""
      }</span>${escapeHtml(e.message)}${
        e.requestId
          ? ` <span class="dim">· request-id ${escapeHtml(e.requestId)}</span>`
          : ""
      }</div>`,
    );
    textLines.push(`error ${head}: ${e.message}`);
  }
  for (const warning of view.warnings) {
    lines.push(
      `<div class="line"><span class="tag warn">note</span>${
        escapeHtml(warning)
      }</div>`,
    );
    textLines.push(`note: ${warning}`);
  }
  if (view.extraHtml) lines.push(view.extraHtml);

  lines.push(
    `<div class="dim">POST ${
      escapeHtml(view.baseURL)
    }/v1/messages · key sent in a header, never shown</div>`,
  );
  lines.push(section("request", view.request, view.open ?? false));
  if (view.response !== undefined) {
    lines.push(section("response", view.response, view.open ?? false));
  }

  return {
    html: `<div class="lk"><div><b>${escapeHtml(view.title)}</b></div>${
      lines.join("")
    }</div>`,
    text: textLines.join("\n"),
  };
}

/** The text blocks of a response, for showing the answer itself. */
export function textHtml(text: string): string {
  return `<div class="text">${
    escapeHtml(text) || '<span class="dim">(no text)</span>'
  }</div>`;
}

/**
 * Shows any value as a collapsible tree under the cell. Use it on SDK
 * objects, presets, or anything else worth looking inside.
 */
export async function show(value: unknown, title = "value"): Promise<void> {
  await display(
    `<div class="lk">${section(title, value, true)}</div>`,
    `${title}: ${JSON.stringify(value, null, 2)}`,
  );
}
