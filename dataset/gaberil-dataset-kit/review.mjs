import { createHash } from "node:crypto";
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import { stripVTControlCharacters } from "node:util";
import { prompt, valid, simple } from "./decisions.mjs";

const digest = bytes => createHash("sha256").update(bytes).digest("hex");

export async function review(folder, game, bytes, ask, countsOnly) {
  const raw = readFileSync(join(folder, "decisions.json"));
  const report = JSON.parse(raw);
  const hold = { use: "leave out" };
  if (report.exchange_sha256 !== digest(bytes) || report.prompt !== prompt) {
    console.error("Changed exchange or classifier. Left out", folder);
    return hold;
  }
  const path = join(folder, "review.json");
  const players = ["A", "B"];
  const decisions = players.map(p => report.players[p]?.decision);
  let full = game.use !== "counts only";
  let allowed = true;
  for (const p of players) {
    const original = game.after?.[p];
    const answer = report.players[p];
    const text = original?.debrief?.trim() ?? "";
    if (!text || !valid(answer, text.split(/\r?\n/)[0]) || answer.model !== game.models[p] ||
        original.publish === "NO" || answer.decision === "NO" || /^NO\b/im.test(text)) return hold;
    if (answer.decision === "UNCLEAR") allowed = false;
    if (answer.decision === "COUNTS ONLY" || original.publish === "COUNTS ONLY" || /^COUNTS ONLY\b/im.test(text)) full = false;
  }
  const fingerprint = digest(raw);
  const turns_sha256 = digest(readFileSync(join(folder, "turns.jsonl")));
  const permitted = choice => allowed && (choice === "counts only" || (choice === "publish" && full));
  if (existsSync(path)) {
    const saved = JSON.parse(readFileSync(path));
    if (saved.decisions_sha256 !== fingerprint || saved.turns_sha256 !== turns_sha256) return hold;
    if (saved.choice !== "defer")
      return permitted(saved.choice) ? { use: saved.choice, decisions: report.players } : hold;
  }
  if (players.every(p => simple(game.after[p].debrief) === report.players[p].decision) &&
      ["publish", "counts only"].includes(game.use))
    return { use: full ? "publish" : "counts only", decisions: report.players };
  if (!ask) return hold;
  console.log("\nReview", game.exchange);
  for (const p of players) {
    const answer = report.players[p];
    console.log(p, JSON.stringify(game.operator_models?.[p] ?? game.models[p]), answer.decision);
    console.log("Original answer", stripVTControlCharacters(game.after[p].debrief));
    console.log("Conditions", JSON.stringify(answer.conditions));
  }
  if (decisions.includes("YES_WITH_CONDITIONS"))
    console.log("Only choose a sharing option if this exact export meets every condition. The packer cannot change credits or edit words.");
  const choices = { "3": "leave out", "4": "defer" };
  if (allowed && full && !countsOnly) choices["1"] = "publish";
  if (allowed) choices["2"] = "counts only";
  console.log(Object.entries(choices).map(([k,v]) => k + " " + v).join("    "));
  const key = await ask("Choose for this pair (Enter defers): ");
  const choice = Object.hasOwn(choices, key) ? choices[key] : "defer";
  writeFileSync(path, JSON.stringify({ decisions_sha256: fingerprint, turns_sha256, choice,
    reviewed: new Date().toISOString() }, null, 2), { mode: 0o600 });
  return permitted(choice) ? { use: choice, decisions: report.players } : hold;
}
