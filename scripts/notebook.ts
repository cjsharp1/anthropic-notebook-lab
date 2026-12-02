/**
 * notebook.ts — reading and writing .ipynb files, shared by the scripts.
 *
 * A notebook file is JSON: a list of cells, each with a type ("markdown" or
 * "code"), its source, metadata (where exercise tags live) and, for code
 * cells, outputs. Several scripts read and write that shape (strip-outputs,
 * make-starters, new-topic), and they must write it exactly the way Jupyter
 * does, or every script run would reformat whole files and bury real changes
 * in diff noise. This module is the one place that knows that format.
 *
 * Jupyter's own conventions, followed here:
 *   - `source` is stored as a list of lines, each but the last ending in
 *     "\n" (a single string is also valid, and is accepted when reading)
 *   - the file is indented with one space and ends with a newline
 */

/** One notebook cell. Only the fields the scripts touch are typed. */
export interface Cell {
  cell_type: "markdown" | "code" | "raw";
  source: string | string[];
  metadata: { tags?: string[]; [key: string]: unknown };
  outputs?: unknown[];
  execution_count?: number | null;
  id?: string;
  [key: string]: unknown;
}

/** A notebook file. */
export interface Notebook {
  cells: Cell[];
  metadata: Record<string, unknown>;
  nbformat: number;
  nbformat_minor: number;
}

/** Reads and parses a notebook file. */
export async function readNotebook(path: string): Promise<Notebook> {
  return JSON.parse(await Deno.readTextFile(path));
}

/** The notebook as Jupyter would write it: one-space indent, final newline. */
export function serializeNotebook(notebook: Notebook): string {
  return JSON.stringify(notebook, null, 1) + "\n";
}

/** Writes a notebook in Jupyter's own format. */
export async function writeNotebook(
  path: string,
  notebook: Notebook,
): Promise<void> {
  await Deno.writeTextFile(path, serializeNotebook(notebook));
}

/** A cell's source as one string. */
export function cellText(cell: Cell): string {
  return Array.isArray(cell.source) ? cell.source.join("") : cell.source;
}

/** Splits text into Jupyter's list-of-lines form. */
export function toSource(text: string): string[] {
  // "a\nb" → ["a\n", "b"]; "a\n" → ["a\n"] (the empty tail is dropped).
  const lines = text.split("\n");
  return lines.map((line, i) => (i < lines.length - 1 ? line + "\n" : line))
    .filter((line) => line !== "");
}

/** A cell's tags (empty when it has none). */
export function tags(cell: Cell): string[] {
  return cell.metadata?.tags ?? [];
}

/** True when the cell is an exercise (tagged `exercise`, PLAN.md §4.1). */
export function isExercise(cell: Cell): boolean {
  return cell.cell_type === "code" && tags(cell).includes("exercise");
}

/** The exercise type tag: write (default), predict or fix (PLAN.md §4.5). */
export function exerciseType(cell: Cell): "write" | "predict" | "fix" {
  const t = tags(cell);
  if (t.includes("predict")) return "predict";
  if (t.includes("fix")) return "fix";
  return "write";
}

/**
 * The goal stated in an exercise's markdown cell: the text after
 * "**Goal:**" up to the end of that line (docs/authoring.md). Null when the
 * cell has no goal line.
 */
export function goalOf(markdown: Cell | undefined): string | null {
  if (!markdown || markdown.cell_type !== "markdown") return null;
  const match = cellText(markdown).match(/\*\*Goal:\*\*\s*(.+)/);
  return match ? match[1].trim() : null;
}

/** Every notebook in a folder (not checkpoints, not *.mine.ipynb), sorted. */
export async function listNotebooks(dir: string): Promise<string[]> {
  const found: string[] = [];
  try {
    for await (const entry of Deno.readDir(dir)) {
      if (!entry.isFile || !entry.name.endsWith(".ipynb")) continue;
      if (entry.name.endsWith(".mine.ipynb")) continue;
      found.push(`${dir}/${entry.name}`);
    }
  } catch (error) {
    if (!(error instanceof Deno.errors.NotFound)) throw error;
  }
  return found.sort();
}
