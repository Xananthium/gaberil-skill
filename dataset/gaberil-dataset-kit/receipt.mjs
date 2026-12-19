// Work from the file the contributor chose to send. Never look in runs/.
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { isDeepStrictEqual, parseArgs } from "node:util";

function describe(bytes) {
  const batch = JSON.parse(bytes);
  if (batch?.what !== "Gaberil games, made with the Gaberil dataset kit" ||
      !Array.isArray(batch.publish) || !Array.isArray(batch.counts_only))
    throw new Error("Expected a games file from pack.mjs");
  // Older batches may have no version or word list digest. Never fill these from today's checkout.
  const protocols = [];
  for (const game of batch.publish) {
    const protocol = {
      prompt_version: game.prompt_version ?? null,
      notes: game.notes ?? null,
      wordlist_sha256: game.wordlist_sha256 ?? null,
    };
    if (!protocols.some(p => isDeepStrictEqual(p, protocol))) protocols.push(protocol);
  }
  return {
    sha256: createHash("sha256").update(bytes).digest("hex"),
    packed: batch.packed ?? null,
    published_games: batch.publish.length,
    counts_only_games: batch.counts_only.length,
    published_protocols: protocols,
  };
}

function main() {
  const { values, positionals: [command, file, ...extra] } = parseArgs({
    allowPositionals: true,
    options: { selection: { type: "string" }, commit: { type: "string" }, hardware: { type: "string" } },
  });
  if (!file || extra.length || !["make", "verify"].includes(command))
    throw new Error("Use node receipt.mjs make|verify FILE");
  const path = file + ".receipt.json";
  const summary = describe(readFileSync(file));
  if (command === "verify") {
    if (Object.keys(values).length) throw new Error("Use options only when making the receipt");
    const receipt = JSON.parse(readFileSync(path, "utf8"));
    if (receipt.version !== 1 || !isDeepStrictEqual(summary, receipt.export))
      throw new Error("The games file and receipt do not match");
    console.log("Export matches the receipt. Contributor statements are unverified.");
    return;
  }
  if (values.selection !== undefined && !["all", "random", "question", "examples"].includes(values.selection))
    throw new Error("Choose all, random, question or examples, or omit --selection");
  if (values.commit !== undefined && !/^(?:[a-f0-9]{40}|[a-f0-9]{64})$/i.test(values.commit))
    throw new Error("Use the full commit ID recorded at run time");
  const receipt = { version: 1, export: summary, contributor_reported: values };
  writeFileSync(path, JSON.stringify(receipt, null, 2) + "\n", { flag: "wx" });
  console.log("Review before sharing:", path);
}

try { main(); }
catch (error) { console.error(error.message); process.exitCode = 1; }
