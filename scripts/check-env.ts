/**
 * check-env.ts — reports what is in your .env file, without revealing it.
 *
 * Run it with:  deno task check-env
 *
 * Carried over from anthropic-chat-lab. It reads .env and nothing else: it
 * makes no API call and does not contact Ollama (notebook 00 does that).
 * The task grants it read access to .env only, so it could not do more if it
 * tried. That is Deno's permission model doing the work a code review would
 * otherwise have to.
 *
 * What it catches is the key you DID put in .env that the lab then refuses:
 * a typo in the variable name, quotes around the value, a stray space, a
 * placeholder, or another provider's key.
 *
 * It never prints any part of the key beyond the public "sk-ant-" prefix.
 * Never print a secret, not to a terminal, not to a log, not to a notebook
 * output that might get committed.
 */

import { parse } from "@std/dotenv";

/** The prefix every Anthropic API key starts with. Safe to show. */
const KEY_PREFIX = "sk-ant-";

/**
 * Reads .env into a plain object, or returns null when the file is missing.
 *
 * Parsed here rather than loaded into Deno.env so the check sees exactly
 * what the file says, not a value that leaked in from the shell.
 */
async function readEnvFile(): Promise<Record<string, string> | null> {
  try {
    return parse(await Deno.readTextFile(".env"));
  } catch (error) {
    if (error instanceof Deno.errors.NotFound) return null;
    throw error;
  }
}

/**
 * Judges the key and returns the problem, or null when it looks right.
 *
 * "Looks right" is all this can say: only a real API call proves a key
 * works. Notebook 00 makes that call.
 */
function keyProblem(key: string): string | null {
  if (key !== key.trim()) return "has spaces before or after it";
  if (/^["']/.test(key)) return "is wrapped in quotes; remove them";
  if (!key.startsWith(KEY_PREFIX)) {
    return `does not start with "${KEY_PREFIX}"; is it another provider's key?`;
  }
  if (key.length < 40) return "is too short to be a real key (a placeholder?)";
  return null;
}

/**
 * Runs the checks and returns an exit code: 0 for success, 1 for failure.
 *
 * Kept in a function so each failure can `return` early; a non-zero exit is
 * how a shell or CI job notices a failure.
 */
async function checkEnvironment(): Promise<number> {
  console.log("Checking .env...\n");

  const env = await readEnvFile();
  if (!env) {
    console.error("FAIL  No .env file.");
    console.error("      Copy the template:  Copy-Item .env.example .env");
    console.error("      (macOS / Linux:     cp .env.example .env)");
    return 1;
  }

  let failed = false;
  const key = env.ANTHROPIC_API_KEY ?? "";

  if (!key) {
    // Not a failure: the local provider needs no key. Claude cells will
    // refuse to run until one is added.
    console.log("none  ANTHROPIC_API_KEY is empty.");
    console.log("      Local (Ollama) cells work without it. To run Claude");
    console.log("      cells, paste a key after ANTHROPIC_API_KEY= in .env.");
    console.log("      Get one at https://console.anthropic.com/settings/keys");
  } else {
    const problem = keyProblem(key);
    if (problem) {
      console.error(`FAIL  ANTHROPIC_API_KEY ${problem}`);
      failed = true;
    } else {
      // Length is safe to show; it says nothing about the secret part.
      console.log(
        `PASS  ANTHROPIC_API_KEY looks well-formed ` +
          `(${KEY_PREFIX}..., ${key.length} characters)`,
      );
    }
  }

  // Local settings have defaults in labkit, so missing ones are a note,
  // not a failure.
  for (const name of ["OLLAMA_BASE_URL", "LOCAL_MODEL", "LOCAL_VISION_MODEL"]) {
    const value = env[name];
    console.log(
      value
        ? `PASS  ${name} = ${value}`
        : `none  ${name} not set; labkit uses its default`,
    );
  }

  // The trap from PLAN.md §11 D3. labkit pins the Claude base URL, so this
  // is harmless here, but worth knowing: any other script using the SDK
  // without a pinned baseURL would send the key to this address.
  if (Deno.env.get("ANTHROPIC_BASE_URL")) {
    console.log("\nnote  Your shell sets ANTHROPIC_BASE_URL (Claude Code");
    console.log("      behind a gateway does this). labkit ignores it and");
    console.log("      always calls https://api.anthropic.com.");
  }

  console.log(failed ? "\n.env needs fixing." : "\n.env looks good.");
  return failed ? 1 : 0;
}

Deno.exit(await checkEnvironment());
