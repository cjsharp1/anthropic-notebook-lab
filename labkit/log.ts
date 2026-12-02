/**
 * log.ts — appends every API call to logs/<date>.jsonl.
 *
 * One JSON object per line: when, which provider and run, the request, the
 * response or error, the priced usage, and how long it took. The same record
 * the other labs keep in their activity logs (PLAN.md §1), and the source
 * `export-questions` reads real request/response snippets from (§4.6).
 *
 * JSON Lines rather than one JSON array, because appending a line never has
 * to read or rewrite the file, and a half-written last line (a kernel killed
 * mid-call) loses one record instead of corrupting the whole file.
 *
 * logs/ is git-ignored. Everything written passes through `redactKey`
 * first, though nothing here should contain the key anyway: the key travels
 * in a request header, and headers are never logged.
 */

import { redactKey, REPO_ROOT } from "./client.ts";

/** One line of the log. */
export interface LogEntry {
  ts: string;
  provider: string;
  run: string | null;
  label: string | null;
  kind: "call" | "stream";
  request: unknown;
  response?: unknown;
  error?: unknown;
  usage?: unknown;
  durationMs: number;
}

/** Today's log file, by local date, so a day's study sits in one file. */
function logPath(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  const day = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${
    pad(now.getDate())
  }`;
  return `${REPO_ROOT}logs/${day}.jsonl`;
}

/**
 * Appends one entry. Never throws: a full disk or a read-only checkout must
 * not break the cell that made the call, so a failure is only reported.
 */
export function appendLog(entry: LogEntry): void {
  try {
    Deno.mkdirSync(`${REPO_ROOT}logs`, { recursive: true });
    Deno.writeTextFileSync(logPath(), JSON.stringify(redactKey(entry)) + "\n", {
      append: true,
    });
  } catch (error) {
    console.warn(`labkit: could not write the call log (${error})`);
  }
}
