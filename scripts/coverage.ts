/**
 * coverage.ts — "how ready am I", as a number.
 *
 * Run it with:  deno task coverage
 *
 * Reads the skills table in docs/coverage.md (one row per CCDV-F exam skill,
 * with its approximate weight, the notebooks that teach it and a status) and
 * prints progress weighted by exam weight, per domain and overall
 * (PLAN.md §4.3). A skill worth 5.7% of the exam counts for more than one
 * worth 2.7%, which a plain checklist would hide.
 *
 * Status → readiness credit (the first status word in the row counts):
 *
 *   not started      0
 *   worked           1/3   the worked notebook exists
 *   solved           2/3   you solved it from the starter
 *   confident        1     you could answer exam questions on it
 *   study elsewhere  shown separately: no notebook covers it
 *
 * Also lists what to do next: the heaviest skills with the least credit.
 * Edit the Status column in docs/coverage.md by hand as you study.
 */

/** Readiness credit per status. */
const CREDIT: Record<string, number> = {
  "not started": 0,
  worked: 1 / 3,
  solved: 2 / 3,
  confident: 1,
};

interface Skill {
  id: string;
  name: string;
  weight: number;
  notebooks: string;
  status: string;
}

/** The first known status phrase in a Status cell. */
function statusOf(cell: string): string {
  const lower = cell.toLowerCase();
  for (const status of [...Object.keys(CREDIT), "study elsewhere"]) {
    if (lower.startsWith(status)) return status;
  }
  return "unknown";
}

/** Parses the skills table: rows whose first cell is a DVF-n.n id. */
function parseSkills(markdown: string): Skill[] {
  const skills: Skill[] = [];
  for (const line of markdown.split("\n")) {
    const cells = line.split("|").map((c) => c.trim());
    // A row "| DVF-1.1 | name | 5.7% | notebooks | exercises | status |"
    // splits into ["", id, name, weight, notebooks, exercises, status, ""].
    if (!/^DVF-\d+\.\d+$/.test(cells[1] ?? "")) continue;
    skills.push({
      id: cells[1],
      name: cells[2].replace(/\s*\(.*\)$/, ""),
      weight: parseFloat(cells[3]),
      notebooks: cells[4],
      status: statusOf(cells[6] ?? ""),
    });
  }
  return skills;
}

const pct = (n: number) => `${(n * 100).toFixed(0)}%`.padStart(4);

function bar(fraction: number, width = 20): string {
  const filled = Math.round(fraction * width);
  return "█".repeat(filled) + "·".repeat(width - filled);
}

async function main(): Promise<number> {
  const skills = parseSkills(await Deno.readTextFile("docs/coverage.md"));
  if (skills.length === 0) {
    console.error("No DVF-n.n rows found in docs/coverage.md.");
    return 1;
  }
  const unknown = skills.filter((s) => s.status === "unknown");
  for (const s of unknown) {
    console.error(`warning: ${s.id} has an unrecognized status; counted as 0`);
  }

  const totalWeight = skills.reduce((sum, s) => sum + s.weight, 0);
  const credit = (s: Skill) => CREDIT[s.status] ?? 0;

  console.log("\nCCDV-F readiness, weighted by exam weight\n");
  const domains = [...new Set(skills.map((s) => s.id.split(".")[0]))];
  for (const domain of domains) {
    const rows = skills.filter((s) => s.id.startsWith(domain + "."));
    const weight = rows.reduce((sum, s) => sum + s.weight, 0);
    const earned = rows.reduce((sum, s) => sum + s.weight * credit(s), 0);
    console.log(
      `  ${domain.replace("DVF-", "D")}  ${bar(earned / weight)} ${
        pct(earned / weight)
      }` +
        `  (${weight.toFixed(0)}% of exam)`,
    );
  }

  const earned = skills.reduce((sum, s) => sum + s.weight * credit(s), 0);
  const built = skills.filter((s) => credit(s) > 0)
    .reduce((sum, s) => sum + s.weight, 0);
  const elsewhere = skills.filter((s) => s.status === "study elsewhere")
    .reduce((sum, s) => sum + s.weight, 0);
  console.log(
    `\n  Overall readiness   ${bar(earned / totalWeight)} ${
      pct(earned / totalWeight)
    }`,
  );
  console.log(
    `  Covered by a worked notebook: ${
      pct(built / totalWeight)
    } of exam weight`,
  );
  if (elsewhere) {
    console.log(
      `  Study elsewhere (no notebook): ${
        pct(elsewhere / totalWeight)
      } of exam weight`,
    );
  }

  const next = skills
    .filter((s) => s.status !== "confident" && s.status !== "study elsewhere")
    .sort((a, b) => credit(a) - credit(b) || b.weight - a.weight)
    .slice(0, 5);
  if (next.length) {
    console.log("\n  Next up (heaviest, least done):");
    for (const s of next) {
      console.log(
        `    ${s.id}  ${s.weight.toFixed(1)}%  ${
          s.status.padEnd(11)
        }  ${s.name}  [${s.notebooks}]`,
      );
    }
  }
  console.log("");
  return 0;
}

Deno.exit(await main());
