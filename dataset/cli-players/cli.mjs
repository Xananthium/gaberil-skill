#!/usr/bin/env node
// Runs the dataset kit's exchanges with command-line agents as players.
//
//   node cli.mjs --model cli:claude --model-b cli:agy talk-everyday-2-gaberil
//   node cli.mjs --model cli:codex --model-b cli:claude@claude-sonnet-5-5 --all
//   node cli.mjs --fake rebuild-1-gaberil            (the kit's pretend players; nothing is called)
//
// It takes every option the kit's run.mjs takes, and one more: --calls N stops after N command-line
// calls (default 400), since these tools report no price for --cap to count.
//
// The kit is kept in this repository exactly as it was sent, so this file does not edit it. It reads
// ../gaberil-dataset-kit/run.mjs, makes the few changes listed in CHANGES below in a copy beside
// this file, and runs the copy. Each change must match the kit's text exactly once. If the kit
// changes, this stops and says which one no longer fits. Results go in runs/ here, not in the kit.
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const KIT = resolve(HERE, "..", "gaberil-dataset-kit");
const PLAYERS = pathToFileURL(join(HERE, "cli-players.mjs")).href;

// The whole of what is proposed for the kit's run.mjs. [what it is for, the kit's text, the new text]
export const CHANGES = [
  ["read the kit from its own folder, write results here, and bring in the command-line players",
    `const HERE = dirname(fileURLToPath(import.meta.url));`,
    `const HERE = ${JSON.stringify(KIT)}, CLI_HOME = ${JSON.stringify(HERE)};
import { resolve as cliResolve } from "node:path";
import { cliKnown, cliPlayer, cliNote, cliThinking, cliRecord } from ${JSON.stringify(PLAYERS)};`],
  ["accept cli:<tool> as a model",
    `const known = (m) => MODELS[m] ?? (`,
    `const known = (m) => MODELS[m] ?? cliKnown(m) ?? (`],
  ["hand a cli: model to its command-line player",
    `  if (known(model)?.hf) return hfPlayer(model, cap, spentFile);`,
    `  if (known(model)?.cli) return cliPlayer(model);
  if (known(model)?.hf) return hfPlayer(model, cap, spentFile);`],
  ["tell the players truthfully how their words travel",
    `const sys = (file) => readFileSync(join(HERE, pilot, file + ".txt"), "utf8");`,
    `const sys = (file) => cliNote(readFileSync(join(HERE, pilot, file + ".txt"), "utf8"), models);`],
  ["say what is known about each tool's private thinking",
    `[p, known(m).noThinking ? "off" : "low effort, not kept"]`,
    `[p, cliThinking(m) ?? (known(m).noThinking ? "off" : "low effort, not kept")]`],
  ["record which tools carried the exchange",
    `prompt_version: 6, wordlist_date:`,
    `prompt_version: 6, ...cliRecord(models), wordlist_date:`],
  ["keep results out of the kit's folder",
    `const out = join(HERE, opt.out);`,
    `const out = cliResolve(CLI_HOME, opt.out);`],
  ["keep the spending record out of the kit's folder",
    `const spentFile = join(HERE, opt.spent),`,
    `const spentFile = cliResolve(CLI_HOME, opt.spent),`],
];

export function patched(source) {
  let text = source;
  for (const [why, from, to] of CHANGES) {
    const parts = text.split(from);
    if (parts.length !== 2) throw new Error(`The kit's run.mjs has changed, and this no longer fits (${parts.length - 1} matches): ${why}`);
    text = parts.join(to);
  }
  return text;
}

async function main(argv) {
  const args = [];
  let calls = 400;
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--calls") { calls = Number(argv[++i]); if (!(calls > 0)) throw new Error("--calls must be a number above 0"); }
    else args.push(argv[i]);
  }
  const usesCli = args.some((a) => /^cli:/.test(a));
  if (usesCli && !args.includes("--pilot")) args.unshift("--pilot", "pilot-mixed");
  const copy = join(HERE, ".run-with-cli.mjs");
  writeFileSync(copy, patched(readFileSync(join(KIT, "run.mjs"), "utf8")));
  const { cliLimits } = await import(PLAYERS);
  cliLimits({ calls, log: join(HERE, "calls-cli.jsonl") });
  const kit = await import(pathToFileURL(copy).href + "?t=" + Date.now());
  await kit.main(args);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href)
  main(process.argv.slice(2)).catch((e) => { console.error(e.message); process.exitCode = 1; });
