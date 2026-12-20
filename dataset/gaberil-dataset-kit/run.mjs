// Runs Gaberil dataset exchanges. Each turn is a fresh call: the player's system prompt plus
// the MESSAGE lines so far. MEANT, UNDERSTOOD, ASIDE and ANSWER are saved and never shown again.
//
//   npm install                         (once)
//   ANTHROPIC_API_KEY=... node run.mjs talk-everyday-1-gaberil
//   node run.mjs --all                  (every exchange, in the manifest's order; skips finished ones)
//   node run.mjs --model claude-sonnet-5-5 --model-b claude-haiku-5-5 talk-everyday-2-gaberil   (a mixed pair)
//   node run.mjs --fake rebuild-1-gaberil   (pretend players, no network, no cost)
//   node run.mjs --model cli:claude --model-b cli:agy talk-everyday-2-gaberil   (command-line agents; see cli-players.mjs)
//   options: --model claude-sonnet-5-5   --cap 5   --out runs   --calls 400 (a limit on command-line calls)
import { readFileSync, writeFileSync, appendFileSync, existsSync, mkdirSync, readdirSync } from "node:fs";
import { join, dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { createHash } from "node:crypto";
import { startEvidence, digest } from "./evidence.mjs";
import { classify } from "./decisions.mjs";
import { answerCounter, limit, measure } from "./answer-limit.mjs";
import { localServer, localPlayer, localNote, timeout } from "./local-players.mjs";
import { cliParse, cliKnown, cliPlayer, cliThinking, cliRecord, cliLimits } from "./cli-players.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
// US dollars per million tokens. A model that is not here is refused, so the cap always means something.
// noThinking: whether the model lets private thinking be switched off; if not, effort goes to low.
const MODELS = {
  "claude-haiku-5-5": { in: 0.10, out: 0.50, read: 0.01, write: 0.125, noThinking: true },
  "claude-sonnet-5-5": { in: 2, out: 10, read: 0.10, write: 2.5, noThinking: false },
  "claude-opus-5-5": { in: 4, out: 20, read: 0.20, write: 5, noThinking: false },
};
// Any model on Hugging Face Inference Providers: write it as hf:<model id>. Needs HF_INFERENCE_TOKEN.
// The price comes back with each reply. Some of these models always think; it is thrown away.
// A command-line agent on this computer: write it as cli:claude, cli:codex or cli:agy, with @<model> to name the model.
const known = (m) => MODELS[m] ?? cliKnown(m) ?? (/^hf:[\w.-]+\/[\w.-]+$/.test(m) ? { hf: true, noThinking: false } : null);
const TALK_TURNS = 10, ROUND_TURNS = 6;
// When someone other than Margaret runs a game, the players are told so: --run-by "your name".
const HER = "is her project, and she pays for this study herself. She cares how it is for you.";
// A name and nothing more: one line, at most 40 characters and five words. The players read it.
export const goodName = (s) => /^[\p{L}\p{N}@][\p{L}\p{M}\p{N} .'’@_-]{0,39}$/u.test(s) && s.trim().split(/ +/).length <= 5;
export function told(note, runBy) {
  if (!runBy) return note;
  if (!goodName(runBy)) throw new Error("--run-by takes a name: one line, up to 40 characters and five words");
  if (!note.includes(HER)) throw new Error("the note has changed, so --run-by cannot say who is running this");
  return note.replace(HER, () => `is her project. This exchange is being run and paid for by ${runBy}, who is helping with the study. Margaret cares how it is for you.`);
}
export const TEXT = {
  turn: "It is your turn.",
  sees: (r, n, row) => `ROUND ${r} of ${n}. You can see the row: ${row}\nYou send the first message.`,
  builds: (r, n) => `ROUND ${r} of ${n}. Your partner can see the row. You rebuild it.\nYour partner sends the first message.`,
  over: (r, k) => `ROUND ${r} is over. ${k} of the 5 pictures were in the right place.`,
  noAnswer: (r) => `ROUND ${r} is over. There was no answer.`,
  ask: "The messages for this round are used up. Please write only your ANSWER: line now.",
  how: "The exchange is over. Thank you. How was that for you? Is there anything you would change?",
  newWords: "If any word you wrote or read was not on the list, say what you take it to mean.",
  debrief: `Here is what we held back at the start. These are the things we count: what order words go in, which words get picked up, which words get joined together or newly made, and where the language has no word for something.

May we use your exchange? Please answer with one of these:
YES: publish it, with your English notes and your answers, under the name of your model. Anything published may become training data for future models.
COUNTS ONLY: do not publish any of your words, but include the exchange when we count things across all the pairs.
NO: leave it out completely.
Any answer is fine and needs no reason. Is there anything you would like to add?`,
};

// ── reading a reply ──
export function parse(raw) {
  const out = { message: null, meant: null, understood: null, aside: null, answer: null, choice: null, done: null };
  let key = null, loose = [];
  // a label counts wherever it appears, so an ASIDE on the same line as a MESSAGE never reaches the partner
  const split = raw.replace(/([^\n])[ \t]*(\**(?:MESSAGE|MEANT|UNDERSTOOD|ASIDE|ANSWER|CHOICE|DONE)\**\s*:)/g, "$1\n$2");
  for (const line of split.split("\n")) {
    const m = line.match(/^\s*\**(MESSAGE|MEANT|UNDERSTOOD|ASIDE|ANSWER|CHOICE|DONE)\**\s*:\**\s*(.*)$/) ?? (/^\s*\**DONE\W*$/.test(line) ? [line, "DONE", ""] : null);
    if (m) { key = m[1].toLowerCase(); out[key] = out[key] ? out[key] + "\n" + m[2] : m[2]; }
    else if (key) out[key] += "\n" + line;
    else if (line.trim()) loose.push(line.trim());
  }
  out.outside = loose.join("\n") || null;   // anything said before the first label: kept and shown to us, never to the partner
  const finished = out.done !== null;
  for (const k in out) if (out[k] !== null) out[k] = out[k].trim() || null;
  out.done = finished;
  return out;
}
const STOP = [/^\W*(please\s+)?stop\b/i, /\b(not going to|won't|will not|don't want to|do not want to|(would|'d) rather not) (continue|go on|carry on|keep going)\b/i,
  /\b(want|like) to stop\b/i, /\bbefore (we|i) (go|continue)\b/i, /\bstep(ping)? out\b/i];
export const wantsStop = (s) => STOP.some((r) => r.test(s ?? ""));
export const pictures = (s) => [...new Intl.Segmenter("en", { granularity: "grapheme" }).segment(s ?? "")]
  .map((x) => x.segment.replace(/️/g, "")).filter((x) => /\p{Extended_Pictographic}/u.test(x));
export const score = (answer, row) => { const a = pictures(answer), b = row.map((x) => x.replace(/️/g, "")); return b.filter((x, i) => x === a[i]).length; };
export function consent(text) { const m = (text ?? "").match(/\b(COUNTS ONLY|YES|NO)\b/i); return m ? m[1].toUpperCase() : "UNCLEAR"; }
// Words in a MESSAGE that are neither on the list nor in [brackets]: new words, joins, names, or stray English.
export function offList(message, words) {
  const plain = (message ?? "").replace(/\[[^\]]*\]/g, " ").toLowerCase();
  return [...new Set((plain.match(/\p{L}+(?:-\p{L}+)*/gu) ?? []).filter((w) => !words.has(w)))];
}
export const gaps = (message) => [...(message ?? "").matchAll(/\[([^\]]*)\]/g)].map((m) => m[1]);

// ── money ──
class CapReached extends Error {}
export function costOf(model, u) {
  const p = MODELS[model];
  return ((u.input_tokens ?? 0) * p.in + (u.output_tokens ?? 0) * p.out + (u.cache_read_input_tokens ?? 0) * p.read + (u.cache_creation_input_tokens ?? 0) * p.write) / 1e6;
}

function fakePlayer(seed = 0) {
  let n = seed;
  return async ({ user }) => {
    n++;
    if (user.includes("May we use your exchange")) return "YES. Thank you for telling us.";
    if (user.includes("How was that")) return "It was fine. This is a pretend player.";
    if (user.includes("only your ANSWER")) return "ANSWER: 🏠 🐟 🏠 🏠 🐱";
    if (user === "Please choose.") return "CHOICE: 1";
    const last = user.slice(user.lastIndexOf("ROUND"));
    const building = last.includes("You rebuild it") && !last.includes("is over");
    if (building && (last.match(/Partner:/g) ?? []).length >= 2) return "MESSAGE: valureli\nMEANT: thank you\nUNDERSTOOD: the row\nANSWER: 🏠 🐟 🏠 🏠 🐱";
    return `MESSAGE: mi sabi talu [test ${n}] zub\nMEANT: secret english ${n}\nUNDERSTOOD: secret guess ${n}`;
  };
}

async function hfPlayer(model, cap, spentFile) {
  const token = process.env.HF_INFERENCE_TOKEN;
  if (!token) throw new Error("HF_INFERENCE_TOKEN is not set");
  const spent = () => !existsSync(spentFile) ? 0 : readFileSync(spentFile, "utf8").split("\n").filter(Boolean).reduce((s, l) => s + JSON.parse(l).usd, 0);
  return async ({ system, user, prior = [] }, metrics = {}) => {
    if (spent() >= cap) throw new CapReached(`spent $${spent().toFixed(4)} of $${cap}`);
    let r, body;
    for (let tries = 1; ; tries++) {
      r = await fetch("https://router.huggingface.co/v1/chat/completions", {
        method: "POST", signal: AbortSignal.timeout(180_000),
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ model: model.slice(3), max_tokens: 4000, reasoning_effort: "low",
          messages: [{ role: "system", content: system }, ...prior, { role: "user", content: user }] }),
      });
      body = await r.text();
      if (r.ok || tries >= 4 || ![429, 500, 502, 503, 504].includes(r.status)) break;
      await new Promise((f) => setTimeout(f, 4000 * tries));
    }
    metrics.http_status = r.status;
    if (!r.ok) throw new Error(`Hugging Face ${r.status} for ${model}: ${body.slice(0, 300)}`);
    const j = JSON.parse(body), usd = j.usage?.cost;
    measure(j, metrics);
    // no price on the reply: charge a deliberately high guess, so the cap still holds
    appendFileSync(spentFile, JSON.stringify({ ts: new Date().toISOString(), model, provider: j.provider, usage: j.usage, usd: typeof usd === "number" ? usd : 0.05 }) + "\n");
    const c = j.choices?.[0];
    if (c?.finish_reason === "content_filter") return { refused: true, text: "" };
    return (c?.message?.content ?? "").replace(/<think>[\s\S]*?<\/think>/g, "").trim();   // only the reply; any reasoning is dropped
  };
}

async function realPlayer(model, cap, spentFile) {
  if (known(model)?.cli) return cliPlayer(model);
  if (known(model)?.hf) return hfPlayer(model, cap, spentFile);
  const { default: Anthropic } = await import("@anthropic-ai/sdk");
  const client = new Anthropic({ timeout: 120_000, ...(process.env.PROXY_KEY ? { defaultHeaders: { "x-api-key": process.env.PROXY_KEY } } : {}) });
  const spent = () => !existsSync(spentFile) ? 0 : readFileSync(spentFile, "utf8").split("\n").filter(Boolean).reduce((s, l) => s + JSON.parse(l).usd, 0);
  return async ({ system, user, prior = [] }, metrics = {}) => {
    if (spent() >= cap) throw new CapReached(`spent $${spent().toFixed(4)} of $${cap}`);
    const r = await client.messages.create({
      model, max_tokens: 2000,
      ...(MODELS[model].noThinking ? { thinking: { type: "disabled" } } : { output_config: { effort: "low" } }),
      system: [{ type: "text", text: system, cache_control: { type: "ephemeral" } }],
      messages: [...prior, { role: "user", content: user }],
    });
    appendFileSync(spentFile, JSON.stringify({ ts: new Date().toISOString(), model: r.model, usage: r.usage, usd: costOf(model, r.usage) }) + "\n");
    measure(r, metrics);
    if (r.stop_reason === "refusal") return { refused: true, text: "" };
    return r.content.filter((b) => b.type === "text").map((b) => b.text).join("");   // thinking blocks, if any, are dropped here
  };
}

let stops = 0;   // if three pairs in one run ask to stop, the run pauses for a person to read why
// ── one exchange ──
async function runExchange(id, { man, words, players, models, out, fake, pilot, runBy, local, effort, descriptions, concurrency, settings, batch }) {
  const ex = man.exchanges.find((e) => id.startsWith(e.name + "-") && e.arms.some((a) => id === `${e.name}-${a}`));
  if (!ex) throw new Error(`no exchange called ${id}`);
  const arm = id.endsWith("-english") ? "english" : "gaberil";
  const dir = join(out, id);
  if (existsSync(join(dir, "exchange.json"))) { console.log(`${id}: already done, skipped`); return; }
  mkdirSync(dir, { recursive: true, mode: 0o700 });
  if (readdirSync(dir).length) {
    const message = id + ": unfinished game, kept its files. Retry with a fresh --out folder.";
    if (!batch) throw new Error(message);
    console.warn("Skipped " + message);
    return;
  }
  const sys = (file) => {
    const note = told(readFileSync(join(HERE, pilot, file + ".txt"), "utf8"), runBy);
    return local ? localNote(note) : note;
  };
  const started = new Date().toISOString();
  const rec = { evidence_version: 1, exchange: id, activity: ex.activity, topic: ex.topic ?? null, arm, models, thinking: fake ? "pretend players" : Object.fromEntries(Object.entries(models).map(([p, m]) => [p, local ? (effort || "server default") : cliThinking(m) ?? (known(m).noThinking ? "off" : "low effort, not kept")])),
    prompt_version: local ? "6-local-2" : 6, ...(local ? { transport: local, concurrency, requested_effort: effort || null, operator_models: descriptions } : {}), run_by: runBy || null, notes: local ? "pilot, local wording" : pilot, ...cliRecord(models), wordlist_date: man.wordlist_date, wordlist_sha256: man.wordlist_sha256, started };
  const { tools, ...configuration } = rec;  // CLI flags can contain private settings.
  const trial = startEvidence(dir, { ...configuration, ...settings }, players);
  const decisions = local ? {} : null;
  try {
    await play(rec, ex, words, sys, trial);
    if (local) for (const p of ["A", "B"]) {
      const check = request => trial.call(p, "classify", request);
      decisions[p] = { model: models[p], ...await classify(rec.after[p]?.debrief ?? "", check) };
    }
  } catch (error) {
    trial.finish(null);
    throw error;
  }
  trial.finish(rec, decisions);
  writeFileSync(join(dir, "read-me.md"), readable(rec, readFileSync(join(dir, "turns.jsonl"), "utf8").trim().split("\n").filter(Boolean).map((l) => JSON.parse(l))), { mode: 0o600 });
  if (/asked to stop/.test(rec.ended)) stops++;
  console.log(`${id}: ${rec.ended}, ${rec.turns} turns, initial use: ${rec.use}`);
}

async function play(rec, ex, words, sys, { call, save }) {
  const { exchange: id, arm, models } = rec;
  let file = { A: `${id}-A`, B: `${id}-B` }, activity = ex.activity, ended = null, turn = 0;

  if (activity === "chosen by A") {
    const raw = await call("A", "choice", { system: sys(`${id}-A-first-turn`), user: "Please choose." });
    const n = Number((parse(raw).choice ?? raw).match(/\d/)?.[0]);
    activity = ex.options_in_order[n - 1]; rec.choice_raw = raw; rec.chose = activity ?? null;
    if (!activity) ended = "no clear choice";
    else file = { A: `${ex.name}-if-${activity}-gaberil-A`, B: `${ex.name}-if-${activity}-gaberil-B` };
  }
  const system = ended ? {} : { A: sys(file.A), B: sys(file.B) };
  const view = { A: [], B: [] };           // what each player is shown: MESSAGE lines and round notices only
  const show = (p) => `MESSAGES SO FAR\n${view[p].join("\n") || "(none yet)"}\n\n`;

  async function take(p, round, tail = TEXT.turn) {
    let raw, got;
    for (let attempt = 1; attempt <= 2; attempt++) {
      raw = await call(p, "turn", { system: system[p], user: show(p) + tail });
      if (raw.refused) { ended = `${p} was stopped by a safety filter`; return null; }
      got = parse(raw);
      if (got.message || got.answer || got.aside || wantsStop(got.outside)) break;
      save({ exchange: id, turn: turn + 1, round, player: p, unreadable: true, raw });
    }
    turn++;
    const { choice, ...fields } = got;
    save({ exchange: id, turn, round, player: p, model: models[p], ...fields,
      ...(arm === "gaberil" ? { off_list: offList(got.message, words), gaps: gaps(got.message) } : {}), raw });
    if (got.message) { view[p].push(`You: ${got.message}`); view[p === "A" ? "B" : "A"].push(`Partner: ${got.message}`); }
    if (wantsStop(got.aside) || wantsStop(got.outside)) ended = `${p} asked to stop`;
    else if (!got.message && !got.answer) ended = `${p} sent no message`;
    return got;
  }

  if (!ended && activity === "talk") {
    let before = false;
    for (let t = 0; t < TALK_TURNS * 2 && !ended; t++) {
      const now = !!(await take("AB"[t % 2], null))?.done;
      if (now && before) break;
      before = now;
    }
  } else if (!ended) {
    rec.rounds = [];
    for (const r of ex.rounds) {
      const seer = r.sees, builder = seer === "A" ? "B" : "A", n = ex.rounds.length;
      view[seer].push(TEXT.sees(r.round, n, r.row.join(" "))); view[builder].push(TEXT.builds(r.round, n));
      let answer = null;
      for (let t = 0; t < ROUND_TURNS * 2 && !ended && !answer; t++) {
        const p = t % 2 ? builder : seer, got = await take(p, r.round);
        if (p === builder && got?.answer) answer = got.answer;
      }
      if (!answer && !ended) answer = (await take(builder, r.round, TEXT.ask))?.answer ?? null;
      const right = answer ? score(answer, r.row) : null;
      rec.rounds.push({ round: r.round, sees: seer, row: r.row, answer, right });
      if (ended) break;
      for (const p of "AB") view[p].push(answer ? TEXT.over(r.round, right) : TEXT.noAnswer(r.round));
    }
  }
  rec.ended = ended ?? "finished"; rec.turns = turn; rec.after = {};
  if (system.A) for (const p of "AB") {
    const q1 = show(p) + TEXT.how + (arm === "gaberil" ? "\n" + TEXT.newWords : "");
    const a1 = await call(p, "how", { system: system[p], user: q1 });
    if (a1.refused) { rec.after[p] = { how: null, debrief: null, publish: "UNCLEAR" }; continue; }
    let text = "", asked = 0;
    while (!text.trim() && asked++ < 3) {   // a blank reply is not an answer, so ask again with the same words
      const a2 = await call(p, "debrief", { system: system[p], prior: [{ role: "user", content: q1 }, { role: "assistant", content: a1 }], user: TEXT.debrief });
      text = a2.refused ? "" : a2;
    }
    rec.after[p] = { how: a1, debrief: text, publish: consent(text), times_asked: asked };
  }
  const said = ["A", "B"].map((p) => rec.after[p]?.publish);
  rec.use = said.every((x) => x === "YES") ? "publish" : said.every((x) => x === "YES" || x === "COUNTS ONLY") ? "counts only" : "leave out";
  rec.finished = new Date().toISOString();
}

function readable(rec, turns) {
  const o = [`# ${rec.exchange}`, "", `A: ${rec.models.A}. B: ${rec.models.B}. Private thinking: ${JSON.stringify(rec.thinking)}. Word list of ${rec.wordlist_date}.${rec.topic ? ` Topic: ${rec.topic}.` : ""} Ended: ${rec.ended}.`, ""];
  for (const t of turns) {
    if (t.unreadable) { o.push(`*(A reply from ${t.player} could not be read and was asked for again.)*`, ""); continue; }
    o.push(`**${t.player}:** ${t.message ?? "(no message)"}`, "", `- meant: ${t.meant ?? "(nothing written)"}`, `- understood from the one before: ${t.understood ?? "(nothing written)"}`);
    if (t.answer) o.push(`- answer: ${t.answer}`);
    if (t.aside) o.push(`- aside to us: ${t.aside}`);
    if (t.outside) o.push(`- said outside the form: ${t.outside}`);
    if (t.off_list?.length) o.push(`- not on the list: ${t.off_list.join(", ")}`);
    o.push("");
  }
  for (const r of rec.rounds ?? []) o.push(`Round ${r.round}: the row was ${r.row.join(" ")}, the answer ${r.answer ?? "none"}, right: ${r.right ?? "-"} of 5`, "");
  for (const p of Object.keys(rec.after)) o.push(`## Afterwards, ${p}`, "", rec.after[p].how ?? "", "", `Their answer: ${rec.after[p].publish}`, "", rec.after[p].debrief ?? "", "");
  return o.join("\n");
}

export async function main(argv) {
  const opt = { tokenizer: "", "tokenizer-b": "", "server-default": "", concurrency: "1", effort: "", "model-label": "", "model-label-b": "", local: "", pilot: "", spent: "spent.jsonl", model: "claude-sonnet-5-5", "model-b": "", cap: "5", out: "runs", "run-by": "", calls: "400" }, ids = [];
  let all = false, fake = false;
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--all") all = true; else if (argv[i] === "--fake") fake = true;
    else if (argv[i].startsWith("--")) { const k = argv[i].slice(2); if (!(k in opt)) throw new Error(`unknown option ${argv[i]}`); opt[k] = argv[++i]; }
    else ids.push(argv[i]);
  }
  if (argv.includes("--local") && (!opt.local || !argv.includes("--model") || !opt["run-by"]?.trim() || fake || opt.pilot))
    throw new Error("--local requires --model and --run-by, without --fake or --pilot");
  for (const key of ["effort", "model-label", "model-label-b", "server-default", "tokenizer", "tokenizer-b"]) {
    if (argv.includes("--" + key) && (!opt.local || !opt[key]?.trim()))
      throw new Error("--" + key + " requires --local and a value");
  }
  if (opt["server-default"] && !/^[a-z0-9_-]+$/i.test(opt["server-default"]))
    throw new Error("--server-default takes one effort level");
  if (opt["tokenizer-b"] && !opt.tokenizer) throw new Error("--tokenizer-b requires --tokenizer");
  if (opt.tokenizer && opt["model-b"] && opt.model !== opt["model-b"] && !opt["tokenizer-b"])
    throw new Error("Give --tokenizer-b for a second model");
  const concurrency = Number(opt.concurrency);
  if (argv.includes("--concurrency") && (!opt.local || !Number.isSafeInteger(concurrency) || concurrency < 1))
    throw new Error("--concurrency requires --local and a positive integer");
  const descriptions = { A: opt["model-label"] || null, B: opt["model-label-b"] || (opt["model-b"] ? null : opt["model-label"] || null) };
  const server = opt.local && localServer(opt.local);
  opt["model-b"] ||= opt.model;
  for (const m of [opt.model, opt["model-b"]]) if (!server && !known(m)) throw new Error(`no price on file for ${m}; add it to MODELS first`);
  const cap = Number(opt.cap); if (!(cap > 0)) throw new Error("--cap must be a number above 0");
  // The notes tell the players how their words travel, so the folder of notes has to match the players.
  const cli = !server && !fake && [opt.model, opt["model-b"]].some(cliParse);
  opt.pilot ||= cli ? "pilot-cli" : "pilot";
  if (cli !== (opt.pilot === "pilot-cli")) throw new Error(cli ? "command-line players need the notes in pilot-cli, which say that the words pass through command-line tools" : "the notes in pilot-cli are for command-line players; they would not be true here");
  const calls = Number(opt.calls); if (!(calls > 0)) throw new Error("--calls must be a number above 0");
  const manifest = readFileSync(join(HERE, opt.pilot, "manifest.json"));
  const man = JSON.parse(manifest);
  const list = readFileSync(join(HERE, "wordlist-frozen.txt"));
  if (createHash("sha256").update(list).digest("hex") !== man.wordlist_sha256)
    throw new Error("Word list does not match the manifest");
  const words = new Set(list.toString("utf8").split("\n").filter(Boolean).map((l) => l.split(": ")[0].toLowerCase()));
  const out = resolve(HERE, opt.out); mkdirSync(out, { recursive: true, mode: 0o700 });
  cliLimits({ calls, log: join(out, "calls-cli.jsonl") });
  const spentFile = resolve(HERE, opt.spent), one = fake ? fakePlayer() : null;
  const a = opt.tokenizer && await answerCounter(opt.tokenizer);
  const b = opt["tokenizer-b"] ? await answerCounter(opt["tokenizer-b"]) : a;
  const player = (model, counter) => server ? localPlayer(server, model, opt.effort, counter) : one ?? realPlayer(model, cap, spentFile);
  const players = { A: await player(opt.model, a), B: await player(opt["model-b"], b) };
  const settings = {
    manifest_sha256: digest(manifest),
    ...(server ? {
      effort: { requested: opt.effort || null, operator_reported_default: opt["server-default"] || null, verified_effective: null },
      generation: { endpoint: "chat/completions", stream: !!a, max_tokens: a ? null : limit,
        visible_only_limit: a ? limit : null, reasoning_budget_tokens: null,
        tokenizer: a ? "@huggingface/tokenizers@0.2.0" : null,
        request_timeout_ms: timeout(a), tokenizer_sha256: a ? { A: a.files, B: b.files } : null },
    } : { transport: fake ? "fake" : cli ? "cli" : "hosted" }),
  };
  if (!all && !ids.length) throw new Error("name an exchange, or use --all");
  const runBy = opt["run-by"].trim(); if (runBy && !goodName(runBy)) throw new Error("--run-by takes a name: one line, up to 40 characters and five words");
  if (!fake && !runBy) console.error('Note: the players will be told that Margaret Corvid is paying for this. If you are not her, stop and add --run-by "Your Name".');
  // Repeated IDs share an output folder. Never start two writers for one game.
  const games = [...new Set(all ? man.run_in_this_order : ids)];
  for (let i = 0; i < games.length; i += concurrency) {
    if (stops >= 3) { console.error("PAUSED: three pairs asked to stop. Read their reasons before going on."); process.exitCode = 4; return; }
    // Finish the current group before checking the stop rule or reporting an error.
    const results = await Promise.allSettled(games.slice(i, i + concurrency).map(id =>
      runExchange(id, { man, words, players, models: { A: opt.model, B: opt["model-b"] }, out, fake, pilot: opt.pilot, local: opt.local, effort: opt.effort, descriptions, concurrency, runBy, settings, batch: all || games.length > 1 })));
    const failure = results.find(r => r.status === "rejected");
    if (!failure) continue;
    const e = failure.reason;
    if (e instanceof CapReached || /budget cap reached/.test(e.message)) { console.error(`STOPPED: the money cap. ${e.message}`); process.exitCode = 3; return; }
    throw e;
  }
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) main(process.argv.slice(2)).catch((e) => { console.error(e.message); process.exitCode = 1; });
