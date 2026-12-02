/**
 * client.ts — one SDK client per provider, and the only code that touches the
 * API key.
 *
 * Both providers use the same `@anthropic-ai/sdk` client class. Only two
 * settings differ (PLAN.md §2):
 *
 *   claude  baseURL https://api.anthropic.com, key from this repo's .env
 *   local   baseURL of Ollama (default http://localhost:11434), dummy key
 *
 * The trap this file exists to avoid (PLAN.md §11 D3): when `baseURL` is not
 * set, the SDK reads ANTHROPIC_BASE_URL from the environment. Claude Code
 * running behind a company gateway sets exactly that variable in your shell,
 * so an unpinned client sends your key to the gateway instead of to
 * Anthropic. The Claude client here pins `baseURL`, as anthropic-chat-lab's
 * server/anthropic.ts does. For the same reason the key is read from this
 * repo's .env file directly, never from the shell's environment.
 *
 * Key rules (PLAN.md §6.1): read from .env, never printed, never logged,
 * never part of a rendered request. Requests carry the key in a header, which
 * labkit never renders; `redactKey` is a second line of defense for anything
 * that is rendered or logged.
 */

import Anthropic from "@anthropic-ai/sdk";
import { VERSION } from "@anthropic-ai/sdk/version";
import { parse } from "@std/dotenv";
import { fromFileUrl } from "@std/path";
import {
  CLAUDE_BASE_URL,
  DEFAULT_MODELS,
  DEFAULT_OLLAMA_BASE_URL,
  type Provider,
} from "./providers.ts";

/** The installed SDK version, printed by notebook 00's setup cell. */
export const SDK_VERSION: string = VERSION;

/**
 * The repo root, found from this file's location rather than the current
 * directory. A notebook's working directory is notebooks/ or starters/
 * depending on where it lives, so a cwd-relative ".env" would break.
 */
export const REPO_ROOT: string = fromFileUrl(new URL("..", import.meta.url));

/** .env, parsed once. Empty object when the file does not exist. */
let envCache: Record<string, string> | null = null;

function readEnv(): Record<string, string> {
  if (envCache) return envCache;
  try {
    envCache = parse(Deno.readTextFileSync(`${REPO_ROOT}.env`));
  } catch (error) {
    if (!(error instanceof Deno.errors.NotFound)) throw error;
    envCache = {};
  }
  return envCache;
}

/** One cached client per provider. Reset by `resetClients`. */
const clients = new Map<Provider, Anthropic>();

/**
 * The SDK client for a provider.
 *
 * For Claude this throws a clear error when .env has no key, instead of
 * letting the SDK go looking for ANTHROPIC_API_KEY in the shell.
 */
export function client(provider: Provider): Anthropic {
  const cached = clients.get(provider);
  if (cached) return cached;

  let created: Anthropic;
  if (provider === "claude") {
    const apiKey = readEnv().ANTHROPIC_API_KEY;
    if (!apiKey) {
      throw new Error(
        "No ANTHROPIC_API_KEY in .env. Add one (see .env.example), check it " +
          "with `deno task check-env`, then run resetClients() or restart " +
          "the kernel.",
      );
    }
    created = new Anthropic({ apiKey, baseURL: CLAUDE_BASE_URL });
  } else {
    created = new Anthropic({
      // Ollama ignores the key, but the SDK requires one to be set.
      apiKey: "ollama",
      baseURL: readEnv().OLLAMA_BASE_URL || DEFAULT_OLLAMA_BASE_URL,
    });
  }
  clients.set(provider, created);
  return created;
}

/**
 * Forgets cached clients and the parsed .env, so the next call re-reads it.
 * Use after editing .env, instead of restarting the kernel.
 */
export function resetClients(): void {
  clients.clear();
  envCache = null;
}

/** Where a provider's requests go, for the rendered request header. */
export function baseURLFor(provider: Provider): string {
  return provider === "claude"
    ? CLAUDE_BASE_URL
    : readEnv().OLLAMA_BASE_URL || DEFAULT_OLLAMA_BASE_URL;
}

/**
 * The default model for a provider and job, with .env overrides applied for
 * local models. Use it in a knobs cell:
 *
 *   model: modelFor(knobs.provider)
 */
export function modelFor(
  provider: Provider,
  job: "text" | "vision" = "text",
): string {
  if (provider === "local") {
    const env = readEnv();
    const override = job === "vision"
      ? env.LOCAL_VISION_MODEL
      : env.LOCAL_MODEL;
    if (override) return override;
  }
  return DEFAULT_MODELS[provider][job];
}

/**
 * Replaces the API key, wherever it appears in a value, with "[REDACTED]".
 *
 * A belt-and-braces check: nothing labkit renders or logs should contain the
 * key in the first place. Returns a copy; the input is not changed.
 */
export function redactKey<T>(value: T): T {
  const key = readEnv().ANTHROPIC_API_KEY;
  if (!key) return value;
  const json = JSON.stringify(value);
  if (json === undefined || !json.includes(key)) return value;
  return JSON.parse(json.replaceAll(key, "[REDACTED]"));
}
