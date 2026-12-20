// An optional classifier can narrow what a contributor may choose.
import { createHash } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { prompt, valid } from "./decisions.mjs";
import { review as choose } from "./sharing.mjs";

const digest = bytes => createHash("sha256").update(bytes).digest("hex");

export async function review(folder, game, bytes, turns, ask, countsOnly) {
  const file = join(folder, "decisions.json");
  if (!existsSync(file)) return choose(folder, game, bytes, turns, ask, countsOnly);
  let classified;
  try {
    const raw = readFileSync(file);
    const report = JSON.parse(raw);
    if (report.exchange_sha256 !== digest(bytes) || report.prompt !== prompt)
      throw new Error("Changed exchange or classifier");
    for (const p of ["A", "B"]) {
      const row = report.players[p];
      const text = game.after?.[p]?.debrief;
      if (!text || !valid(row, text) || row.model !== game.models[p])
        throw new Error("Invalid interpretation");
    }
    classified = { players: report.players, sha256: digest(raw) };
  } catch {
    console.error("Missing or changed classification, left out", folder);
    return { use: "leave out" };
  }
  return choose(folder, game, bytes, turns, ask, countsOnly, classified);
}
