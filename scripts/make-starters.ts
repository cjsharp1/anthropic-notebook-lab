/**
 * make-starters.ts — builds starters/ from the worked notebooks/.
 *
 * Run it with:  deno task starters         (writes starters/)
 *               deno task check-starters   (writes nothing; fails if
 *                                           starters/ is out of date)
 *
 * Each topic ships twice (PLAN.md §4.1): the worked notebook, every cell
 * filled in, and a starter where the exercise cells are stubs. The reader
 * writes the code that matters in the starter and checks it against the
 * worked version. Starters are generated, never hand-edited, so the two can
 * never drift apart: check-starters fails when they have.
 *
 * What changes in a starter:
 *
 *   - Every code cell tagged `exercise` is rebuilt from three kinds of line
 *     in the worked cell (docs/authoring.md):
 *         plain lines              the answer: removed
 *         lines ending // @keep    kept as they are (a signature, a variable
 *                                  later cells use), marker removed
 *         lines starting
 *         // @starter <code>       starter only: <code> is put back
 *     and it opens with `// TODO (<type>): <goal>`, the goal copied from the
 *     "**Goal:**" line in the markdown cell above. A `fix` exercise puts
 *     its broken code in @starter lines; a `predict` exercise puts its
 *     placeholder there.
 *   - In the worked notebook the @keep markers are left in place; they are
 *     harmless comments and show the author what the starter keeps.
 *   - The opening cell gets a note saying it is a generated starter.
 *   - All outputs are cleared.
 *
 * Everything else (explanations, knobs, setup, demonstration cells) is
 * copied unchanged, so a starter runs top to bottom up to its first TODO.
 */

import {
  type Cell,
  cellText,
  exerciseType,
  goalOf,
  isExercise,
  listNotebooks,
  type Notebook,
  readNotebook,
  serializeNotebook,
  toSource,
} from "./notebook.ts";

const KEEP = /\s*\/\/\s*@keep\s*$/;
const STARTER = /^(\s*)\/\/\s*@starter ?(.*)$/;

/** The starter version of one exercise cell's source. */
export function starterSource(
  worked: string,
  type: string,
  goal: string,
): string {
  const out = [`// TODO (${type}): ${goal}`];
  for (const line of worked.split("\n")) {
    const starterOnly = line.match(STARTER);
    if (starterOnly) out.push(starterOnly[1] + starterOnly[2]);
    else if (KEEP.test(line)) out.push(line.replace(KEEP, ""));
  }
  return out.join("\n");
}

/** Builds a starter notebook from a worked one. Throws on authoring errors. */
export function makeStarter(path: string, worked: Notebook): Notebook {
  const starter: Notebook = structuredClone(worked);
  const name = path.split("/").pop()!;

  starter.cells = starter.cells.map((cell: Cell, i: number) => {
    const copy: Cell = { ...cell };
    if (copy.cell_type === "code") {
      copy.outputs = [];
      copy.execution_count = null;
    }
    if (!isExercise(cell)) return copy;

    const goal = goalOf(starter.cells[i - 1]);
    if (!goal) {
      throw new Error(
        `${path}: exercise in cell ${i + 1} has no "**Goal:**" line in the ` +
          `markdown cell above it (docs/authoring.md).`,
      );
    }
    copy.source = toSource(
      starterSource(cellText(cell), exerciseType(cell), goal),
    );
    return copy;
  });

  const first = starter.cells[0];
  if (first?.cell_type === "markdown") {
    first.source = toSource(
      cellText(first) +
        `\n\n> **Starter notebook**, generated from \`notebooks/${name}\` by ` +
        "`deno task starters`. Do not edit it: save a copy as " +
        `\`${name.replace(".ipynb", ".mine.ipynb")}\` (git-ignored) and ` +
        "solve the TODO cells there. The worked notebook has the answers.",
    );
  }
  return starter;
}

async function main(): Promise<number> {
  const checkOnly = Deno.args.includes("--check");
  const workedPaths = await listNotebooks("notebooks");
  const expected = new Map<string, string>();

  for (const path of workedPaths) {
    const name = path.split("/").pop()!;
    expected.set(
      `starters/${name}`,
      serializeNotebook(makeStarter(path, await readNotebook(path))),
    );
  }

  const existing = await listNotebooks("starters");
  const stale: string[] = [];
  for (const [path, content] of expected) {
    let current: string | null = null;
    try {
      current = await Deno.readTextFile(path);
    } catch { /* missing: counts as stale */ }
    if (current !== content) stale.push(path);
  }
  const orphans = existing.filter((path) => !expected.has(path));

  if (checkOnly) {
    if (stale.length === 0 && orphans.length === 0) {
      console.log(`Checked ${expected.size} starter(s): up to date.`);
      return 0;
    }
    for (const path of stale) console.error(`  out of date: ${path}`);
    for (const path of orphans) console.error(`  no worked notebook: ${path}`);
    console.error("\nRun `deno task starters` and commit the result.");
    return 1;
  }

  await Deno.mkdir("starters", { recursive: true });
  for (const path of stale) await Deno.writeTextFile(path, expected.get(path)!);
  for (const path of orphans) await Deno.remove(path);
  console.log(
    `Starters: ${stale.length} written, ${orphans.length} removed, ` +
      `${expected.size - stale.length} already up to date.`,
  );
  return 0;
}

if (import.meta.main) Deno.exit(await main());
