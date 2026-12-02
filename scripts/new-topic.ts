/**
 * new-topic.ts — creates a new topic notebook from the template.
 *
 * Run it with:  deno task new <name>         e.g. deno task new streaming
 *               deno task new <NN>-<name>    e.g. deno task new 03-streaming
 *
 * With a bare name it takes the next free number (99 is reserved for the
 * scratch notebook). With a number it uses that one, which is how the
 * topics planned in PLAN.md §4 keep their numbers when built out of order.
 *
 * It copies templates/topic.ipynb to notebooks/NN-<name>.ipynb and fills in
 * the number and title. The template's opening cell is full of TODO
 * placeholders on purpose: `deno task audit-comments` fails until they are
 * replaced with a real explanation (PLAN.md §4.2), so a topic cannot be
 * committed half-written without the gate noticing.
 *
 * Next steps are printed: write the opening cell, follow docs/authoring.md,
 * update PLAN.md §4 and docs/coverage.md.
 */

import {
  cellText,
  listNotebooks,
  readNotebook,
  toSource,
  writeNotebook,
} from "./notebook.ts";

/** "prompt-caching" → "Prompt caching". */
function titleOf(name: string): string {
  const words = name.replace(/-/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

async function main(): Promise<number> {
  const arg = Deno.args[0];
  const match = arg?.match(/^(?:(\d{2})-)?([a-z0-9]+(?:-[a-z0-9]+)*)$/);
  if (!match) {
    console.error("Usage: deno task new <name> | <NN>-<name>");
    console.error(
      "  name: lowercase words joined by hyphens, e.g. prompt-caching",
    );
    return 1;
  }
  const [, requested, name] = match;

  const existing = await listNotebooks("notebooks");
  const used = new Set(
    existing.map((path) => path.split("/").pop()!.slice(0, 2)),
  );
  let number = requested;
  if (!number) {
    const taken = [...used].map(Number).filter((n) => n !== 99);
    number = String(Math.max(-1, ...taken) + 1).padStart(2, "0");
  }
  if (used.has(number)) {
    console.error(`Notebook number ${number} is already used in notebooks/.`);
    return 1;
  }

  const target = `notebooks/${number}-${name}.ipynb`;
  const notebook = await readNotebook("templates/topic.ipynb");
  for (const cell of notebook.cells) {
    const text = cellText(cell)
      .replaceAll("{{NN}}", number)
      .replaceAll("{{TITLE}}", titleOf(name));
    cell.source = toSource(text);
  }
  await writeNotebook(target, notebook);

  console.log(`Created ${target}\n`);
  console.log("Next:");
  console.log("  1. Write the opening cell (replace every TODO). Until then");
  console.log("     `deno task audit-comments` fails, on purpose.");
  console.log("  2. Follow docs/authoring.md for the rest of the anatomy.");
  console.log("  3. Update the PLAN.md §4 table and docs/coverage.md.");
  console.log(
    "  4. `deno task starters`, `deno task strip`, `deno task check`.",
  );
  return 0;
}

Deno.exit(await main());
