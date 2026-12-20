// Build from the approved export in memory. Never walk the private run folders.
import { checksums, digest } from "./evidence.mjs";

const encode = value => Buffer.from(JSON.stringify(value, null, 2) + "\n");

export async function bundle(batch, included) {
  const { zipSync } = await import("fflate").catch(() => {
    throw new Error("Run npm install with optional dependencies to make an evidence ZIP");
  });
  const games = encode(batch);
  const config = encode({ version: 1, publish: included.map(item => item.config) });
  const results = encode({
    version: 1, packed: batch.packed, games_sha256: digest(games), config_sha256: digest(config),
    publish: included.map(item => item.results),
    release: included.map(item => ({ run_id: item.config.run_id,
      results_sha256: item.results_sha256, reviewed_at: item.reviewed })),
    counts_only: batch.counts_only.length,
  });
  const files = { "games.json": games, "config.json": config, "results.json": results };
  return Buffer.from(zipSync({ ...files, SHA256SUMS: Buffer.from(checksums(files)) }));
}
