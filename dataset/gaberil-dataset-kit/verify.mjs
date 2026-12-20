// Check an extracted evidence ZIP without access to the source machine or a model.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { isDeepStrictEqual } from "node:util";
import { digest, checksums } from "./evidence.mjs";

function verify(folder) {
  const read = name => readFileSync(join(folder, name));
  const files = { "games.json": read("games.json"), "config.json": read("config.json"), "results.json": read("results.json") };
  if (checksums(files) !== read("SHA256SUMS").toString()) throw new Error("File checksums do not match");
  const batch = JSON.parse(files["games.json"]), configs = JSON.parse(files["config.json"]), results = JSON.parse(files["results.json"]);
  if (configs.version !== 1 || results.version !== 1 || results.config_sha256 !== digest(files["config.json"]) ||
      results.games_sha256 !== digest(files["games.json"]) || results.counts_only !== batch.counts_only.length ||
      [configs.publish, results.publish, results.release].some(rows => rows.length !== batch.publish.length))
    throw new Error("Batch summaries do not match");
  for (const [i, game] of batch.publish.entries()) {
    const config = configs.publish[i], run = results.publish[i], release = results.release[i];
    const turns = game.turns.map(turn => JSON.stringify(turn) + "\n").join("");
    if (config.exchange !== game.exchange || config.run_id !== run.run_id || release.run_id !== run.run_id ||
        run.status !== "complete" || run.config_sha256 !== digest(JSON.stringify(config, null, 2) + "\n") ||
        release.results_sha256 !== digest(JSON.stringify(run, null, 2) + "\n") || run.conversation_sha256 !== digest(turns))
      throw new Error("Runtime record does not match published game " + i);
    for (const p of ["A", "B"]) {
      const { recorded_answer, recorded_choice, ...decision } = run.players[p];
      if (recorded_answer !== game.after[p].debrief || recorded_choice !== game.after[p].publish ||
          decision.model !== game.models[p] || (game.reviewed_decisions && !isDeepStrictEqual(decision, game.reviewed_decisions[p])))
        throw new Error("Publication answer does not match published game " + i);
    }
  }
  console.log("Verified", batch.publish.length, "published conversations and the transfer of", results.counts_only, "counts-only records.");
}

try { verify(process.argv[2] ?? "."); }
catch (error) { console.error(error.message); process.exitCode = 1; }
