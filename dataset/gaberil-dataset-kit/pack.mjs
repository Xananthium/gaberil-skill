// Makes a file to review before sharing.
//   node pack.mjs "the name you want credited"            (reads runs/)
//   node pack.mjs "the name you want credited" runs runs-mixed
// Games where BOTH players said YES go in whole. For COUNTS ONLY, numbers go in and no words.
// For everything else, only how many there were. Pretend games are skipped.
import { readEvidence } from "./evidence.mjs";
import { unassisted } from "./decisions.mjs";
import { bundle } from "./bundle.mjs";
import { review } from "./review.mjs";
import { createInterface } from "node:readline/promises";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync, readdirSync, existsSync } from "node:fs";
import { join } from "node:path";
const args = process.argv.slice(2);
const withEvidence = args.includes("--evidence");
const included = [];
const interactive = args.includes("--review");
const countsOnly = args.includes("--counts-only");
for (const flag of ["--review", "--counts-only", "--evidence"]) if (args.includes(flag)) args.splice(args.indexOf(flag), 1);
if (args.some(a => a.startsWith("--"))) throw new Error("Use pack.mjs [--evidence] [--review] [--counts-only] credit [folders...]");
const [by, ...dirs] = args;
if (!by?.trim()) { console.error('Say who to credit, like this:  node pack.mjs "Your name"'); process.exit(1); }
const out = { what: "Gaberil games, made with the Gaberil dataset kit", by: by.trim(), packed: new Date().toISOString(), licence: "CC BY 4.0", publish: [], counts_only: [], left_out: 0, unfinished: 0, without_run_by: 0 };
let terminal;
async function ask(question) {
  terminal ??= createInterface({ input: process.stdin, output: process.stdout });
  return terminal.question(question);
}
try {
  for (const dir of dirs.length ? dirs : ["runs"]) {
    if (!existsSync(dir)) { console.error(`There is no folder called ${dir} here.`); process.exit(1); }
    for (const name of readdirSync(dir)) {
      const f = join(dir, name, "exchange.json");
      if (!existsSync(f)) { if (existsSync(join(dir, name, "turns.jsonl"))) out.unfinished++; continue; }
      const folder = join(dir, name);
      const bytes = readFileSync(f);
      let e, evidence;
      try {
        e = JSON.parse(bytes);
        if (e.thinking === "pretend players") continue;
        evidence = readEvidence(folder, e, bytes);
        if (withEvidence && !evidence) throw new Error("Missing runtime record");
        if (evidence?.results.calls.some(c => c.phase === "debrief" && ["length", "max_tokens"].includes(c.finish_reason)))
          throw new Error("Incomplete debrief");
      } catch {
        console.error("Missing or changed evidence, left out", folder);
        out.left_out++;
        continue;
      }
      const classified = evidence ? !!evidence.decisions : existsSync(join(folder, "decisions.json"));
      const checked = classified ? await review(folder, e, bytes, interactive ? ask : null, countsOnly, evidence) : null;
      if (!classified && (interactive || existsSync(join(folder, "review.json")))) {
        console.error("Missing decisions.json, left out", folder);
        out.left_out++;
        continue;
      }
      const answers = ["A", "B"].map(p => unassisted(e.after?.[p]).decision);
      // A stale summary must never grant permission, even for counts.
      if (checked ? checked.use === "leave out" : !["publish", "counts only"].includes(e.use) ||
          !answers.every(a => a === "YES" || a === "COUNTS ONLY")) {
        out.left_out++;
        continue;
      }
      if (!e.run_by) out.without_run_by++;
      const turns = (evidence?.turns ?? readFileSync(join(folder, "turns.jsonl"))).toString().split("\n").filter(Boolean).map((l) => JSON.parse(l));
      if (!countsOnly && (checked ? checked.use === "publish" : e.use === "publish" && answers.every(a => a === "YES"))) {
        // Command-line flags belong to the runner. They can contain private settings.
        const record = { ...e, turns };
        for (const tool of Object.values(record.tools ?? {})) delete tool.extra_flags;
        if (checked) record.reviewed_decisions = checked.decisions;
        out.publish.push(record);
        if (withEvidence) included.push({ config: evidence.config, results: evidence.results,
          results_sha256: evidence.results_sha256, reviewed: checked?.reviewed ?? null });
      } else out.counts_only.push({ exchange: e.exchange, arm: e.arm, activity: e.activity, models: e.models, turns: e.turns,
        words_per_message: turns.filter((t) => t.message).map((t) => t.message.split(/\s+/).length), right_per_round: e.rounds?.map((r) => r.right) ?? null,
        brackets_used: turns.reduce((n, t) => n + (t.gaps?.length ?? 0), 0), words_not_on_the_list: turns.reduce((n, t) => n + (t.off_list?.length ?? 0), 0) });
    }
  }
} finally { terminal?.close(); }
const filename = `gaberil-games-${by.trim().toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "games"}${countsOnly ? "-counts" : ""}.json`;
const file = withEvidence ? filename.replace(/\.json$/, "-evidence.zip") : filename;
const bytes = withEvidence ? await bundle(out, included) : JSON.stringify(out, null, 1);
writeFileSync(file, bytes, { flag: "wx", mode: 0o600 });
console.log("SHA-256", createHash("sha256").update(bytes).digest("hex"), file);
console.log(`Made ${file}: ${out.publish.length} to publish, ${out.counts_only.length} as numbers only, ${out.left_out} left out, ${out.unfinished} unfinished.`);
if (out.without_run_by) console.log(`${out.without_run_by} of these were run without --run-by, so their players were told that Margaret Corvid was paying. Please say so if that was not true.`);
