/**
 * strip-outputs.ts — clears every cell output from the lab's notebooks.
 *
 * Run it with:  deno task strip          (clears outputs in place)
 *               deno task strip-check    (changes nothing; fails if any
 *                                         notebook still has outputs)
 *
 * Why this exists: a notebook saves its outputs inside the .ipynb file, next
 * to the code. In this lab those outputs are full API requests and responses,
 * costs, and model text. Committing them bloats diffs with noise that changes
 * on every run, and one careless cell (printing a header, dumping an env var)
 * would put a secret into git history, where deleting it later does not
 * remove it. So the rule is: notebooks are committed with outputs cleared.
 * PLAN.md §2 and §8.
 *
 * The pre-commit hook in .githooks/ runs the --check mode, so a commit with
 * outputs fails instead of leaking. Install the hook once with
 * `deno task hooks`.
 *
 * What gets cleared, per code cell: `outputs`, `execution_count`, and the
 * `execution` timing metadata some editors add. Cell tags (`exercise`,
 * `write`, `predict`, `fix`) are kept: the starter generator depends on
 * them.
 *
 * Your working copies (*.mine.ipynb) are skipped. They are git-ignored, and
 * their outputs are your own work.
 */

import { walk } from "@std/fs";

/** Folders that hold committed notebooks. */
const NOTEBOOK_DIRS = ["notebooks", "starters", "templates"];

/** The parts of a notebook this script reads or changes. */
interface Cell {
  cell_type: string;
  outputs?: unknown[];
  execution_count?: number | null;
  metadata?: Record<string, unknown>;
}
interface Notebook {
  cells: Cell[];
}

/**
 * Clears one notebook's outputs in memory. Returns true when anything changed.
 *
 * Only code cells carry outputs; markdown and raw cells are left alone.
 */
function strip(notebook: Notebook): boolean {
  let changed = false;
  for (const cell of notebook.cells) {
    if (cell.cell_type !== "code") continue;
    if (cell.outputs?.length) {
      cell.outputs = [];
      changed = true;
    }
    if (cell.execution_count != null) {
      cell.execution_count = null;
      changed = true;
    }
    if (cell.metadata && "execution" in cell.metadata) {
      delete cell.metadata.execution;
      changed = true;
    }
  }
  return changed;
}

/** Every committed .ipynb under the notebook folders that exist. */
async function findNotebooks(): Promise<string[]> {
  const found: string[] = [];
  for (const dir of NOTEBOOK_DIRS) {
    try {
      await Deno.stat(dir);
    } catch {
      continue; // folder not created yet in this build step
    }
    for await (const entry of walk(dir, { exts: [".ipynb"] })) {
      if (entry.path.includes(".ipynb_checkpoints")) continue;
      if (entry.name.endsWith(".mine.ipynb")) continue;
      found.push(entry.path.replace(/\\/g, "/"));
    }
  }
  return found.sort();
}

async function main(): Promise<number> {
  const checkOnly = Deno.args.includes("--check");
  const paths = await findNotebooks();
  const dirty: string[] = [];

  for (const path of paths) {
    const notebook: Notebook = JSON.parse(await Deno.readTextFile(path));
    if (!strip(notebook)) continue;
    dirty.push(path);
    if (!checkOnly) {
      // One-space indent and a trailing newline is how Jupyter itself
      // writes .ipynb files, so stripping does not reformat the whole file.
      await Deno.writeTextFile(path, JSON.stringify(notebook, null, 1) + "\n");
    }
  }

  if (dirty.length === 0) {
    console.log(`Checked ${paths.length} notebook(s): no outputs.`);
    return 0;
  }

  if (checkOnly) {
    console.error(`${dirty.length} notebook(s) still have outputs:\n`);
    for (const path of dirty) console.error(`  ${path}`);
    console.error("\nRun `deno task strip`, then stage the notebooks again.");
    return 1;
  }

  console.log(`Stripped outputs from ${dirty.length} notebook(s):`);
  for (const path of dirty) console.log(`  ${path}`);
  return 0;
}

Deno.exit(await main());
