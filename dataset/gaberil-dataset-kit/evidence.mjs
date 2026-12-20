// One recorder per exchange. Only the packer may decide what leaves this folder.
import { createHash, randomUUID } from "node:crypto";
import { appendFileSync, existsSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { countsPrompt, prompt, unassisted } from "./decisions.mjs";

export const digest = bytes => createHash("sha256").update(bytes).digest("hex");
const now = () => new Date().toISOString();
const json = value => JSON.stringify(value, null, 2) + "\n";
const fresh = { flag: "wx", mode: 0o600 };
const sources = ["run.mjs", "evidence.mjs", "local-players.mjs", "answer-limit.mjs", "decisions.mjs", "sharing.mjs", "cli-players.mjs"];
const scripts = Object.fromEntries(sources.map(name => [name, digest(readFileSync(new URL(name, import.meta.url)))]));

export function checksums(files) {
  return Object.entries(files).map(([name, bytes]) => digest(bytes) + "  " + name + "\n").join("");
}

export function startEvidence(folder, settings, players) {
  const file = name => join(folder, name);
  const config = { version: 1, run_id: randomUUID(), recorded_at: now(), node: process.version,
    scripts_sha256: scripts, ...settings };
  const bytes = json(config);
  writeFileSync(file("config.json"), bytes, fresh);
  writeFileSync(file("turns.jsonl"), "", fresh);
  const results = { version: 1, run_id: config.run_id, config_sha256: digest(bytes),
    status: "running", players: {}, calls: [] };
  function checkpoint() {
    writeFileSync(file("results.tmp"), json(results), fresh);
    renameSync(file("results.tmp"), file("results.json"));
  }
  checkpoint();

  const conversation = createHash("sha256");
  function save(turn) {
    const line = JSON.stringify(turn) + "\n";
    appendFileSync(file("turns.jsonl"), line);
    conversation.update(line);
  }

  async function call(player, phase, request) {
    const event = { player, phase, started: now(), system_sha256: digest(request.system),
      input_sha256: digest(JSON.stringify(request)),
      prompt_tokens: null, completion_tokens: null, reasoning_tokens: null, visible_tokens: null };
    const start = performance.now();
    try {
      const answer = await players[player](request, event);
      event.status = answer.refused ? "refused" : "ok";
      if (!answer.refused) {
        event.answer_sha256 = digest(answer);
        if (phase === "debrief") results.players[player] = { recorded_answer: answer };
      }
      return answer;
    } catch (error) {
      event.status = error.name === "TimeoutError" ? "timeout" : "failed";
      throw error;
    } finally {
      event.finished = now();
      event.elapsed_ms = Math.round(performance.now() - start);
      results.calls.push(event);
      checkpoint();
    }
  }

  function finish(game, decisions) {
    const files = { "config.json": bytes, "turns.jsonl": readFileSync(file("turns.jsonl")) };
    results.conversation_sha256 = conversation.digest("hex");
    results.finished = now();
    results.status = game ? "complete" : "failed";
    if (game) {
      results.ended = game.ended;
      results.turns = game.turns;
      files["exchange.json"] = JSON.stringify(game, null, 1);
      results.exchange_sha256 = digest(files["exchange.json"]);
      if (decisions) {
        const report = { exchange_sha256: results.exchange_sha256, prompt, countsPrompt,
          players: decisions, classified: results.finished };
        files["decisions.json"] = json(report);
        results.decisions_sha256 = digest(files["decisions.json"]);
        writeFileSync(file("decisions.json"), files["decisions.json"], fresh);
      }
      for (const p of ["A", "B"]) {
        const answer = game.after[p]?.debrief ?? null;
        results.players[p] = { recorded_answer: answer, recorded_choice: game.after[p]?.publish ?? null,
          ...(decisions?.[p] ?? { model: game.models[p], ...unassisted(game.after[p]) }) };
      }
    }
    checkpoint();
    files["results.json"] = json(results);
    // Write the completion marker last. A crashed or incomplete game cannot be packed.
    writeFileSync(file("SHA256SUMS"), checksums(files), fresh);
    if (game) writeFileSync(file("exchange.json"), files["exchange.json"], fresh);
  }
  return { call, save, finish };
}

// Verify the exact bytes used below. Never infer yesterday's settings from today's checkout.
export function readEvidence(folder, game, bytes) {
  const read = name => readFileSync(join(folder, name));
  const marked = game.evidence_version !== undefined ||
    ["config.json", "results.json", "SHA256SUMS"].some(name => existsSync(join(folder, name)));
  if (!marked) return null;
  const files = { "config.json": read("config.json"), "turns.jsonl": read("turns.jsonl"), "exchange.json": bytes };
  const local = ["server", "ollama", "lmstudio"].includes(game.transport);
  if (local) files["decisions.json"] = read("decisions.json");
  files["results.json"] = read("results.json");
  const config = JSON.parse(files["config.json"]), results = JSON.parse(files["results.json"]);
  if (game.evidence_version !== 1 || config.version !== 1 || results.version !== 1 ||
      config.run_id !== results.run_id || results.status !== "complete" || config.exchange !== game.exchange ||
      results.config_sha256 !== digest(files["config.json"]) || results.exchange_sha256 !== digest(bytes) ||
      results.conversation_sha256 !== digest(files["turns.jsonl"]) ||
      (local && results.decisions_sha256 !== digest(files["decisions.json"])) ||
      checksums(files) !== read("SHA256SUMS").toString())
    throw new Error("Changed or incomplete evidence");
  return { config, results, results_sha256: digest(files["results.json"]),
    turns: files["turns.jsonl"], decisions: files["decisions.json"] };
}
