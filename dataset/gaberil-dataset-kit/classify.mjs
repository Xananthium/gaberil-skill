// Optional, local only. Keep the original game and the interpretation separate.
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import { createHash } from "node:crypto";
import { localServer, localPlayer } from "./local-players.mjs";
import { classify, prompt, countsPrompt } from "./decisions.mjs";

const folders = process.argv.slice(2);
if (!folders.length) throw new Error("Give one or more game folders containing exchange.json");
for (const folder of folders) {
  const path = join(folder, "decisions.json");
  if (existsSync(path)) { console.log("Already classified", folder); continue; }
  const bytes = readFileSync(join(folder, "exchange.json"));
  const game = JSON.parse(bytes);
  if (game.evidence_version) throw new Error("Cannot replace a missing runtime decision");
  if (!["server", "lmstudio", "ollama"].includes(game.transport))
    throw new Error("This command is only for games played with --local");
  const server = localServer(game.transport);
  const record = { exchange_sha256: createHash("sha256").update(bytes).digest("hex"),
    prompt, countsPrompt, players: {} };
  for (const p of ["A", "B"]) {
    const model = game.models[p];
    const player = localPlayer(server, model, game.requested_effort);
    const text = game.after[p]?.debrief ?? "";
    record.players[p] = { model, ...await classify(text, player) };
  }
  record.classified = new Date().toISOString();
  writeFileSync(path, JSON.stringify(record, null, 2), { flag: "wx", mode: 0o600 });
  console.log(game.exchange, ...Object.values(record.players).map(r => r.decision));
}
