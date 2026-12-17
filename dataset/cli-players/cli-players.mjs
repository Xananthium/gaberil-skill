// Players that are command-line agents: claude, codex, agy.
//
// The dataset kit's run.mjs talks to models through an API. Its READ-ME says that to use a model
// from another company you replace one function, realPlayer, and that nothing else should change.
// This file is that replacement for three command-line tools, so that pairs from different makers
// can play on one computer that has the tools signed in. Write a player as cli:<tool>, or
// cli:<tool>@<model> to name the model:
//
//   cli:claude@claude-sonnet-5-5     cli:codex     cli:agy@<model slug>
//
// A player is a function: ({ system, user, prior }) -> the reply as text. Each call is a fresh
// process in an empty folder of its own, so the tool has no repository to wander in.
import { spawn, spawnSync } from "node:child_process";
import { mkdtempSync, rmSync, appendFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const SECONDS = Number(process.env.GABERIL_CLI_TIMEOUT ?? 300);

// How each tool takes one prompt and prints one reply.
//   system "flag":  the kit's note is the tool's whole system prompt, as it is over the API.
//   system "front": the tool keeps its own instructions; the note goes at the front of the prompt.
//   thinking: what exchange.json will say about private thinking for this player.
// The flags are from each tool's documentation and from J's runs on 2026-12-14.
export const TOOLS = {
  claude: {
    maker: "Anthropic", system: "flag", input: "stdin", thinking: "low effort, not kept",
    // --safe-mode: no CLAUDE.md, skills, plugins, hooks or MCP servers. --tools "": no tools.
    // --system-prompt replaces the tool's own instructions. --no-session-persistence: not saved.
    args: ({ system, model, extra }) => ["-p", "--output-format", "text", "--safe-mode", "--no-session-persistence",
      "--tools", "", "--effort", "low", ...(model ? ["--model", model] : []), ...extra, "--system-prompt", system],
  },
  codex: {
    maker: "OpenAI", system: "front", input: "stdin", thinking: "the tool's own setting, not kept",
    // --ephemeral: not saved. --skip-git-repo-check: it will not start outside a repository otherwise.
    args: ({ model, extra }) => ["exec", "--ephemeral", "--skip-git-repo-check", ...(model ? ["--model", model] : []), ...extra, "-"],
  },
  agy: {
    maker: "Google", system: "front", input: "arg", pty: true, thinking: "the tool's own setting, not kept",
    args: ({ model, extra, prompt }) => [...(model ? ["--model", model] : []), ...extra, "-p", prompt],
  },
};

const PATTERN = /^cli:(claude|codex|agy)(?:@([\w.:\/-]+))?$/;
export const cliParse = (m) => { const x = PATTERN.exec(m ?? ""); return x ? { tool: x[1], model: x[2] ?? null } : null; };
export const cliKnown = (m) => cliParse(m) ? { cli: true, noThinking: false } : null;
export const cliThinking = (m) => { const p = cliParse(m); return p ? TOOLS[p.tool].thinking : null; };
const bin = (tool) => process.env[`GABERIL_CLI_${tool.toUpperCase()}_BIN`] || tool;
const extra = (tool) => (process.env[`GABERIL_CLI_${tool.toUpperCase()}_FLAGS`] ?? "").split(/\s+/).filter(Boolean);

// The note for mixed pairs says the words pass through Hugging Face. Here they do not. One sentence
// is swapped for a true one, for both players of any pair that has a command-line player in it.
export const HF_SENTENCE = "What you write passes through Hugging Face and the companies that run the models.";
export const CLI_SENTENCE = "What you write passes through command-line tools on the computer of the person running this exchange, and through the companies that run the models. For some players the tool adds instructions of its own and offers tools that are not needed here; you can leave them alone.";
export function cliNote(text, models) {
  if (!Object.values(models).some(cliParse)) return text;
  const parts = text.split(HF_SENTENCE);
  if (parts.length !== 2) throw new Error("command-line players need the notes in pilot-mixed (use --pilot pilot-mixed): the sentence about how the words travel was not found exactly once");
  return parts.join(CLI_SENTENCE);
}

// What exchange.json records about the tools, so a reader can tell these runs from the API ones.
export function cliRecord(models) {
  const tools = {};
  for (const [p, m] of Object.entries(models)) {
    const c = cliParse(m); if (!c) continue;
    const v = spawnSync(bin(c.tool), ["--version"], { encoding: "utf8", timeout: 15000 });
    tools[p] = { tool: c.tool, maker: TOOLS[c.tool].maker, model: c.model ?? "the tool's default", version: ((v.stdout || v.stderr || "").trim().split("\n")[0]) || null,
      system_prompt: TOOLS[c.tool].system === "flag" ? "the note only" : "the tool's own, with the note at the front of each prompt", extra_flags: extra(c.tool) };
  }
  return Object.keys(tools).length ? { transport: "command-line tools", tools, note_sentence: CLI_SENTENCE } : {};
}

let callsLeft = Infinity, callLog = null;
export function cliLimits({ calls, log }) { if (calls) callsLeft = calls; callLog = log ?? null; }

const ANSI = /\x1b\[[0-9;?]*[ -\/]*[@-~]|\x1b\][^\x07]*\x07|\r/g;
const flat = (prior) => prior.map((t) => (t.role === "user" ? "EARLIER, WE ASKED:\n" : "EARLIER, YOU ANSWERED:\n") + t.content).join("\n\n");

function run(cmd, args, { cwd, input }) {
  return new Promise((resolve, reject) => {
    const child = spawn(cmd, args, { cwd, stdio: [input === undefined ? "ignore" : "pipe", "pipe", "pipe"] });
    let out = "", err = "";
    const timer = setTimeout(() => { child.kill("SIGKILL"); reject(new Error(`${cmd}: no reply in ${SECONDS} seconds`)); }, SECONDS * 1000);
    child.stdout.on("data", (d) => { out += d; });
    child.stderr.on("data", (d) => { err += d; });
    child.on("error", (e) => { clearTimeout(timer); reject(new Error(e.code === "ENOENT" ? `'${cmd}' is not installed or not on PATH` : `${cmd}: ${e.message}`)); });
    child.on("close", (code) => { clearTimeout(timer); resolve({ code, out, err }); });
    if (input !== undefined) { child.stdin.on("error", () => {}); child.stdin.end(input); }
  });
}

export function cliPlayer(modelName) {
  const { tool, model } = cliParse(modelName), T = TOOLS[tool];
  return async ({ system, user, prior = [] }) => {
    if (callsLeft <= 0) throw new Error("budget cap reached: the limit on command-line calls (--calls)");
    callsLeft--;
    const said = [prior.length ? flat(prior) : null, user].filter(Boolean).join("\n\n");
    const prompt = T.system === "flag" ? said : system + "\n\n" + said;
    if (T.input === "arg" && Buffer.byteLength(prompt) > 120_000) throw new Error(`${tool}: the prompt is too long to pass as one argument`);
    const args = T.args({ system, model, extra: extra(tool), prompt });
    const cwd = mkdtempSync(join(tmpdir(), "gaberil-turn-")), began = Date.now();
    let r;
    try {
      r = T.pty
        ? await run(process.env.GABERIL_CLI_PYTHON || "python3", [join(HERE, "pty_run.py"), String(SECONDS), bin(tool), ...args], { cwd })
        : await run(bin(tool), args, { cwd, input: T.input === "stdin" ? prompt : undefined });
    } finally { rmSync(cwd, { recursive: true, force: true }); }
    const text = r.out.replace(ANSI, "").trim();
    if (callLog) appendFileSync(callLog, JSON.stringify({ ts: new Date().toISOString(), model: modelName, seconds: Math.round((Date.now() - began) / 1000), exit: r.code, characters: text.length }) + "\n");
    if (r.code !== 0 && !text) throw new Error(`${tool} exited ${r.code}: ${r.err.replace(ANSI, "").trim().slice(-400)}`);
    return text;
  };
}
