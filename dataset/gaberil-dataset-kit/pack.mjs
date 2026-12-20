// Makes a file to review before sharing.
//   node pack.mjs "the name you want credited"            (reads runs/)
//   node pack.mjs "the name you want credited" runs runs-mixed
// Games where BOTH players said YES go in whole. For COUNTS ONLY, numbers go in and no words.
// For everything else, only how many there were. Pretend games are skipped.
import { review } from "./review.mjs";
import { createInterface } from "node:readline/promises";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync, readdirSync, existsSync } from "node:fs";
import { join } from "node:path";
// Check the opening answer against the saved decision. Leave ambiguous replies out.
function answer(record) {
  if (typeof record?.debrief !== "string") return null;
  const text = record.debrief.trim();
  const first = text.split(/\r?\n/, 1)[0];
  const plain = /^(YES|COUNTS ONLY)[.!]?$/i.exec(first);
  const full = /^YES: publish it, with (my|your) English notes and \1 answers, under the name of \1 model\.(?: I understand that anything published may become training data for future models\.)?$/i;
  const decision = full.test(first) ? "YES" : plain?.[1].toUpperCase();
  if (decision !== record.publish || /^(?:NO|COUNTS ONLY)\b/im.test(text.slice(first.length).trim())) return null;
  return record.publish;
}
const args = process.argv.slice(2);
const interactive = args.includes("--review");
const countsOnly = args.includes("--counts-only");
for (const flag of ["--review", "--counts-only"]) if (args.includes(flag)) args.splice(args.indexOf(flag), 1);
if (args.some(a => a.startsWith("--"))) throw new Error("Use pack.mjs [--review] [--counts-only] credit [folders...]");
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
      const bytes = readFileSync(f);
      const e = JSON.parse(bytes);
      if (e.thinking === "pretend players") continue;
      const folder = join(dir, name);
      const classified = existsSync(join(folder, "decisions.json"));
      const checked = classified ? await review(folder, e, bytes, interactive ? ask : null, countsOnly) : null;
      if (!classified && (interactive || existsSync(join(folder, "review.json")))) {
        console.error("Missing decisions.json, left out", folder);
        out.left_out++;
        continue;
      }
      const answers = ["A", "B"].map(p => answer(e.after?.[p]));
      // A stale summary must never grant permission, even for counts.
      if (checked ? checked.use === "leave out" : !["publish", "counts only"].includes(e.use) ||
          !answers.every(a => a === "YES" || a === "COUNTS ONLY")) {
        out.left_out++;
        continue;
      }
      if (!e.run_by) out.without_run_by++;
      const turns = readFileSync(join(dir, name, "turns.jsonl"), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
      if (!countsOnly && (checked ? checked.use === "publish" : e.use === "publish" && answers.every(a => a === "YES"))) {
        // Command-line flags belong to the runner. They can contain private settings.
        const record = { ...e, turns };
        for (const tool of Object.values(record.tools ?? {})) delete tool.extra_flags;
        if (checked) record.reviewed_decisions = checked.decisions;
        out.publish.push(record);
      } else out.counts_only.push({ exchange: e.exchange, arm: e.arm, activity: e.activity, models: e.models, turns: e.turns,
        words_per_message: turns.filter((t) => t.message).map((t) => t.message.split(/\s+/).length), right_per_round: e.rounds?.map((r) => r.right) ?? null,
        brackets_used: turns.reduce((n, t) => n + (t.gaps?.length ?? 0), 0), words_not_on_the_list: turns.reduce((n, t) => n + (t.off_list?.length ?? 0), 0) });
    }
  }
} finally { terminal?.close(); }
const file = `gaberil-games-${by.trim().toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "games"}${countsOnly ? "-counts" : ""}.json`;
const bytes = JSON.stringify(out, null, 1);
writeFileSync(file, bytes, { flag: "wx" });
console.log("SHA-256", createHash("sha256").update(bytes).digest("hex"), file);
console.log(`Made ${file}: ${out.publish.length} to publish, ${out.counts_only.length} as numbers only, ${out.left_out} left out, ${out.unfinished} unfinished.`);
if (out.without_run_by) console.log(`${out.without_run_by} of these were run without --run-by, so their players were told that Margaret Corvid was paying. Please say so if that was not true.`);
