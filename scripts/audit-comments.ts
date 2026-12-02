/**
 * audit-comments.ts — checks that every source file and notebook explains
 * itself.
 *
 * Run it with:  deno task audit-comments
 *
 * Carried over from anthropic-chat-lab and extended to notebooks. The rules
 * (PLAN.md §8) are easy to state and impossible to verify by memory across
 * dozens of files, so this walks the tree and checks. It is deliberately
 * crude: it can tell a present explanation from an absent one, not a good
 * one from a bad one. What it catches is the file written in a hurry that
 * never got its explanation, which is the realistic failure.
 *
 * Three checks:
 *
 *   1. TypeScript files (labkit/, scripts/) open with a block comment,
 *      before any code, that names the file and is long enough to be an
 *      overview rather than a label.
 *   2. Worked notebooks (notebooks/) open with a markdown cell of real
 *      length that no longer holds the template's TODO placeholders, and
 *      every code cell has a markdown cell directly above it saying what it
 *      demonstrates. starters/ are generated from notebooks/ and templates/
 *      are meant to be unfinished, so neither is audited.
 *   3. Every function, class or constant exported from labkit/ is named in
 *      docs/labkit.md, so the helper reference cannot silently fall behind
 *      the code (PLAN.md §5.1).
 */

import { walk } from "@std/fs";
import { basename } from "@std/path";
import { type Cell, cellText as text, goalOf, isExercise } from "./notebook.ts";

/**
 * Minimum prose in a .ts header. Below this you get a label
 * ("utils.ts — utilities"), not an overview. Same value as chat-lab.
 */
const MIN_HEADER_CHARS = 120;

/**
 * Minimum length of a notebook's opening markdown cell. It has to cover the
 * concept, what to watch for, provider support and what the exam cares
 * about (PLAN.md §5.1), which does not fit in a couple of sentences.
 */
const MIN_INTRO_CHARS = 400;

/** One problem found, with where it is. */
interface Miss {
  path: string;
  reason: string;
}

/** Every file with one of `exts` under `dir`, or none if `dir` is absent. */
async function filesIn(dir: string, exts: string[]): Promise<string[]> {
  const found: string[] = [];
  try {
    for await (const entry of walk(dir, { exts, includeDirs: false })) {
      if (entry.path.includes(".ipynb_checkpoints")) continue;
      if (entry.name.endsWith(".d.ts")) continue;
      if (entry.name.endsWith(".mine.ipynb")) continue;
      found.push(entry.path.replace(/\\/g, "/"));
    }
  } catch (error) {
    if (!(error instanceof Deno.errors.NotFound)) throw error;
  }
  return found.sort();
}

// ---------------------------------------------------------------------------
// 1. TypeScript headers
// ---------------------------------------------------------------------------

/**
 * Checks one .ts file's opening comment. Returns the problem, or null.
 *
 * The comment must come first: an explanation below the imports is not on
 * the first screen of someone who just opened the file.
 */
function auditHeader(path: string, source: string): string | null {
  const trimmed = source.trimStart();
  const end = trimmed.indexOf("*/");
  if (!trimmed.startsWith("/*") || end === -1) {
    return "no block comment before the first line of code";
  }
  const comment = trimmed.slice(0, end + 2);

  // Measure the prose, not the comment furniture.
  const prose = comment
    .replace(/^\/\*+/, "")
    .replace(/\*+\/$/, "")
    .split("\n")
    .map((line) => line.replace(/^\s*\*/, "").trim())
    .join(" ")
    .trim();

  const name = basename(path);
  if (!comment.includes(name)) {
    return `header does not name the file ("${name}")`;
  }
  if (prose.length < MIN_HEADER_CHARS) {
    return `header is ${prose.length} chars: a label, not an overview`;
  }
  return null;
}

// ---------------------------------------------------------------------------
// 2. Notebooks
// ---------------------------------------------------------------------------

/** Checks one notebook. Returns every problem found. */
function auditNotebook(cells: Cell[]): string[] {
  const problems: string[] = [];
  const first = cells[0];

  if (!first || first.cell_type !== "markdown") {
    problems.push("does not open with a markdown cell");
  } else {
    const intro = text(first);
    if (intro.trim().length < MIN_INTRO_CHARS) {
      problems.push(
        `opening cell is ${intro.trim().length} chars ` +
          `(needs ${MIN_INTRO_CHARS}+: concept, what to watch for, ` +
          `provider support, what the exam cares about)`,
      );
    }
    if (/\bTODO\b/.test(intro)) {
      problems.push("opening cell still has the template's TODO placeholders");
    }
  }

  // Each code cell needs a markdown cell immediately above it. Cell numbers
  // are 1-based to match what an editor shows.
  cells.forEach((cell, i) => {
    if (cell.cell_type !== "code") return;
    const above = cells[i - 1];
    if (!above || above.cell_type !== "markdown" || !text(above).trim()) {
      problems.push(`code cell ${i + 1} has no markdown cell above it`);
    }
    // A Deno kernel race found in step 4: it can report a cell finished
    // before sending the cell's console output, and the client drops what
    // arrives late. Silently, and only some of the time. labkit's flush()
    // waits for delivery (labkit/inspect.ts has the measurements).
    const source = text(cell);
    const lastLine = source.trimEnd().split("\n").at(-1)?.trim() ?? "";
    if (
      /\bconsole\.(log|error|warn|table)\(/.test(source) &&
      lastLine !== "await flush();"
    ) {
      problems.push(
        `code cell ${i + 1} prints with console but does not end with ` +
          "`await flush();` (the kernel can drop its last output)",
      );
    }
    if (isExercise(cell) && above?.cell_type === "markdown" && !goalOf(above)) {
      // make-starters copies this goal into the starter's TODO line, and
      // fails without it; catching it here names the cell earlier.
      problems.push(
        `exercise in cell ${
          i + 1
        } has no "**Goal:**" line in the markdown above it`,
      );
    }
  });

  return problems;
}

// ---------------------------------------------------------------------------
// 3. labkit exports documented
// ---------------------------------------------------------------------------

/**
 * Names exported from a labkit module. A regex, not a parser: labkit's
 * export style is plain `export function|class|const|let|type|interface`,
 * and keeping it that way is part of keeping labkit readable.
 */
function exportedNames(source: string): string[] {
  const pattern =
    /^export\s+(?:async\s+)?(?:function\*?|class|const|let|type|interface)\s+([A-Za-z_$][\w$]*)/gm;
  return [...source.matchAll(pattern)].map((match) => match[1]);
}

// ---------------------------------------------------------------------------

async function main(): Promise<number> {
  const misses: Miss[] = [];

  const sources = [
    ...(await filesIn("labkit", [".ts"])),
    ...(await filesIn("scripts", [".ts"])),
  ];
  for (const path of sources) {
    const reason = auditHeader(path, await Deno.readTextFile(path));
    if (reason) misses.push({ path, reason });
  }

  const notebooks = await filesIn("notebooks", [".ipynb"]);
  for (const path of notebooks) {
    const { cells } = JSON.parse(await Deno.readTextFile(path));
    for (const reason of auditNotebook(cells)) {
      misses.push({ path, reason });
    }
  }

  const labkitFiles = sources.filter((path) => path.startsWith("labkit/"));
  if (labkitFiles.length > 0) {
    let reference = "";
    try {
      reference = await Deno.readTextFile("docs/labkit.md");
    } catch {
      misses.push({ path: "docs/labkit.md", reason: "missing" });
    }
    for (const path of labkitFiles) {
      for (const name of exportedNames(await Deno.readTextFile(path))) {
        // Backticked, so a name that happens to appear in prose does not
        // count as documented.
        if (reference && !reference.includes("`" + name)) {
          misses.push({
            path,
            reason: `export \`${name}\` is not documented in docs/labkit.md`,
          });
        }
      }
    }
  }

  console.log(
    `\nChecked ${sources.length} TypeScript file(s) and ` +
      `${notebooks.length} notebook(s).\n`,
  );

  if (misses.length === 0) {
    console.log("Every file and notebook explains itself.\n");
    return 0;
  }

  console.log(`${misses.length} problem(s):\n`);
  for (const miss of misses) {
    console.log(`  ${miss.path}`);
    console.log(`    ${miss.reason}\n`);
  }
  return 1;
}

Deno.exit(await main());
