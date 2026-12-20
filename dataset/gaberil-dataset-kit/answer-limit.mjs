// A gateway's generation limit can include thinking. Count the answer we actually keep.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";

export const limit = 4000;

export async function answerCounter(folder) {
  const { Tokenizer } = await import("@huggingface/tokenizers").catch(() => {
    throw new Error("Run npm install with optional dependencies to use --tokenizer");
  });
  const files = {};
  function load(name) {
    const bytes = readFileSync(join(folder, name));
    files[name] = createHash("sha256").update(bytes).digest("hex");
    return JSON.parse(bytes);
  }
  const tokenizer = new Tokenizer(load("tokenizer.json"), load("tokenizer_config.json"));
  return {
    files,
    count: text => tokenizer.encode(text, { add_special_tokens: false }).ids.length,
  };
}

const tokens = n => Number.isSafeInteger(n) && n >= 0 ? n : null;

export function measure(data, metrics) {
  if (data.usage) {
    const u = data.usage;
    metrics.prompt_tokens = tokens(u.prompt_tokens ?? u.input_tokens);
    metrics.completion_tokens = tokens(u.completion_tokens ?? u.output_tokens);
    metrics.reasoning_tokens = tokens(u.completion_tokens_details?.reasoning_tokens ?? u.output_tokens_details?.reasoning_tokens);
  }
  const reason = data.choices?.[0]?.finish_reason ?? data.stop_reason;
  if (reason) metrics.finish_reason = ["stop", "length", "content_filter", "end_turn", "max_tokens", "stop_sequence", "refusal"].includes(reason) ? reason : "other";
}

async function* events(body) {
  // One event can span network chunks, including the middle of a UTF-8 character.
  let buffer = "";
  for await (const chunk of body.pipeThrough(new TextDecoderStream("utf-8", { fatal: true }))) {
    buffer += chunk;
    let boundary;
    while ((boundary = /\r?\n\r?\n/.exec(buffer))) {
      const block = buffer.slice(0, boundary.index);
      buffer = buffer.slice(boundary.index + boundary[0].length);
      const lines = block.split(/\r?\n/).filter(line => line.startsWith("data:"));
      if (lines.length) yield lines.map(line => line.slice(5).trimStart()).join("\n");
    }
  }
}

// Require a complete, normally stopped answer. A cut-off publication decision is unsafe.
export async function streamAnswer(response, counter, metrics) {
  let text = "", stopped = false, nextCheck = limit;
  function check(final = false) {
    const count = counter.count(text.trim());
    // A few trailing tokens can merge as more text arrives. The final count is exact.
    if (final || count > limit + 16) metrics.visible_tokens = count;
    if (count > limit + (final ? 0 : 16)) {
      metrics.over_limit = true;
      throw new Error("Visible answer exceeds 4000 tokens");
    }
    nextCheck = text.length + Math.max(16, Math.floor((limit - count) / 2));
  }
  for await (const event of events(response.body)) {
    if (event.trim() === "[DONE]") {
      if (!stopped) break;
      check(true);
      return text.trim();
    }
    let data;
    try { data = JSON.parse(event); }
    catch { throw new Error("Invalid local chat stream"); }
    if (data.error || !Array.isArray(data.choices) || data.choices.length > 1)
      throw new Error("Unexpected local chat stream");
    measure(data, metrics);
    const choice = data.choices[0];
    if (!choice) continue;  // final usage
    if (stopped || (choice.index ?? 0) !== 0) throw new Error("Unexpected extra local answer");
    if (choice.finish_reason === "content_filter" || choice.delta?.refusal) return { refused: true };
    const content = choice.delta?.content;
    if (content != null) {
      if (typeof content !== "string") throw new Error("Expected text from local server");
      text += content;
      if (/<\/?think\b/i.test(text)) throw new Error("Streaming needs separate reasoning fields");
      // BPE tokens can straddle chunks. Recount whole text, never add up chunk sizes.
      if (text.length >= nextCheck) check();
    }
    if (choice.finish_reason) {
      if (choice.finish_reason !== "stop") break;
      stopped = true;
    }
  }
  throw new Error("Incomplete local reply. Check the model and context window.");
}
