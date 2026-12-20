// Reading the saved answers costs no model calls. Never edit either player's words.
import { createHash } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { stripVTControlCharacters } from "node:util";

const digest = bytes => createHash("sha256").update(bytes).digest("hex");
const players = ["A", "B"];
const hold = { use: "leave out" };

export function simple(text) {
  const line = text.trim().replace(/^\*\*(.+?)\*\*([.!]?)$/, "$1$2");
  const full = /^YES: publish it, with (my|your) English notes and \1 answers, under the name of \1 model\.(?: I understand that anything published may become training data for future models\.)?$/i;
  if (full.test(line)) return "YES";
  return /^(YES|NO|COUNTS ONLY)[.!]?$/i.exec(line)?.[1].toUpperCase();
}

export const mentionsCounts = text => /\bCOUNTS[\s_-]+ONLY\b/i.test(text);

export function refuses(text) {
  // The debrief also asks for additions. A player can have none and still say yes.
  const no = /^\s*(?:[-*#>]+\s*)?NO\b(?!\s+(?:(?:other|further|separate|more|additional)\s+)?(?:additions?|asides?|referrals?|regrets?|comments?|questions?|objections?)\b)/im;
  if (no.test(text) || /\b(?:my (?:choice|decision|answer) is|actually,?|changed my mind[.,:]?)\s+\**no\b/i.test(text)) return true;
  if (/\b(?:do not|don['’]t|never)\s+(?:include|use|count|consent)\b|\bleave (?:it|this|me|the exchange) out\b/i.test(text)) return true;
  if (/\b(?:decline|refuse) (?:to (?:participate|publish)|permission)\b|\b(?:withdraw|revoke) (?:my )?(?:permission|consent)\b/i.test(text)) return true;
  // The standard counts-only choice itself says “do not publish”.
  return !mentionsCounts(text) && /\b(?:do not|don['’]t|never)\s+(?:publish|share|release)\b/i.test(text);
}

export function publicationTerms(text) {
  return text.split(/\r?\n/).map(s => s.trim().replace(/^\**YES\**[.!,:]?\s+/i, "")).filter(s =>
    /\b(?:credit (?:me|us|this)|(?:credit|credited) as|attribut(?:e|ion)|publish (?:it |this )?(?:as|under|only|if|with)|on (?:the )?condition|only if|provided that|as long as|please (?:remove|change)|anonymi[sz]e|redact|human (?:review|decision)|only (?:publish|share)|before you (?:publish|share))\b/i.test(s));
}

export function unassisted(record) {
  const text = typeof record?.debrief === "string" ? record.debrief.trim() : "";
  const [opening, ...rest] = text.split(/\r?\n/);
  const choice = simple(opening);
  const conditions = publicationTerms(text);
  const later = rest.join("\n");
  const reconsider = /\b(?:unless|withhold|omit|exclude|retract|changed my mind|keep .* private|(?:share|publish|include).* except)\b/i;
  let decision = "UNCLEAR";
  if (record?.publish === "NO" || refuses(text)) decision = "NO";
  else if (choice && choice === record?.publish && !conditions.length && !mentionsCounts(later) && !reconsider.test(later))
    decision = choice;
  return { method: "javascript", decision, conditions };
}

export async function review(folder, game, bytes, turns, ask, countsOnly, classified) {
  const path = join(folder, "review.json");
  const exchange_sha256 = digest(bytes);
  let full = game.use !== "counts only";
  if (!["publish", "counts only", "leave out"].includes(game.use)) return hold;
  let automatic = game.use !== "leave out";
  let allowed = true;
  const decisions = {};
  const decisions_sha256 = classified?.sha256;
  for (const p of players) {
    const original = game.after?.[p];
    if (typeof original?.debrief !== "string" || !original.debrief.trim()) return hold;
    const text = original.debrief;
    if (!["YES", "COUNTS ONLY", "UNCLEAR"].includes(original.publish) ||
        /^(?:UNCLEAR|MAYBE|UNDECIDED|UNSURE|N\/A)[.!?]?$/i.test(text.trim())) return hold;
    const answer = unassisted(original);
    if (answer.decision === "NO") return hold;
    if (answer.decision === "UNCLEAR") automatic = false;
    if (original.publish === "COUNTS ONLY" || mentionsCounts(text)) full = false;
    decisions[p] = classified?.players[p] ?? answer;
    if (classified) {
      const reading = decisions[p];
      if (reading.decision === "NO") return hold;
      if (reading.decision === "UNCLEAR" || reading.failed) allowed = false;
      if (reading.decision === "COUNTS ONLY" || original.publish === "COUNTS ONLY" || mentionsCounts(text)) {
        full = false;
        if (reading.decision !== "COUNTS ONLY") allowed = false;
      }
      if (simple(text) !== reading.decision) automatic = false;
    }
  }
  if (game.use === "leave out" && !players.some(p => game.after[p].publish === "UNCLEAR")) return hold;
  const permitted = choice => allowed && (choice === "counts only" || (choice === "publish" && full));
  const share = (use, reviewed) => ({ use, reviewed, decisions: classified?.players });
  const turns_sha256 = digest(turns);
  if (existsSync(path)) {
    let saved;
    try { saved = JSON.parse(readFileSync(path)); }
    catch { console.error("Unreadable review, left out", folder); return hold; }
    // Early classified reviews bound the exchange through decisions.json.
    if (saved?.decisions_sha256 !== decisions_sha256 || saved?.turns_sha256 !== turns_sha256 ||
        ((!classified || saved.exchange_sha256 !== undefined) && saved.exchange_sha256 !== exchange_sha256)) return hold;
    if (saved.choice !== "defer")
      return permitted(saved.choice) ? share(saved.choice, saved.reviewed) : hold;
    automatic = false;
  }
  if (automatic && allowed) return share(full ? "publish" : "counts only");
  if (!ask) return hold;
  console.log("\nReview", JSON.stringify(game.exchange), JSON.stringify(folder));
  for (const p of players) {
    console.log(p, JSON.stringify(game.operator_models?.[p] ?? game.models?.[p]), decisions[p].decision);
    console.log("Original answer", stripVTControlCharacters(game.after[p].debrief));
    console.log("Conditions", JSON.stringify(decisions[p].conditions));
  }
  console.log("Share only if both answers clearly allow it and this exact file meets every condition. If in doubt, defer.");
  const choices = { "3": "leave out", "4": "defer" };
  if (allowed && full && !countsOnly) choices["1"] = "publish";
  if (allowed) choices["2"] = "counts only";
  console.log(Object.entries(choices).map(([key, value]) => key + " " + value).join("    "));
  const key = await ask("Choose for this pair (Enter defers): ");
  const choice = Object.hasOwn(choices, key) ? choices[key] : "defer";
  const reviewed = new Date().toISOString();
  writeFileSync(path, JSON.stringify({ exchange_sha256, decisions_sha256, turns_sha256, choice, reviewed }, null, 2), { mode: 0o600 });
  return permitted(choice) ? share(choice, reviewed) : hold;
}
