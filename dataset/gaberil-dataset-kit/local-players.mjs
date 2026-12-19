// Both players use one server. Never fall back to a hosted provider.
export function localServer(name) {
  if (name === "ollama") return { url: "http://127.0.0.1:11434/v1" };
  if (name === "lmstudio") return { url: "http://127.0.0.1:1234/v1" };
  if (name !== "server" || !process.env.GABERIL_BASE_URL)
    throw new Error("Use --local ollama, lmstudio or server (set GABERIL_BASE_URL including /v1)");
  const url = new URL(process.env.GABERIL_BASE_URL);
  if (url.username || url.password || url.search || url.hash ||
      !(url.protocol === "https:" || (url.protocol === "http:" && ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname))))
    throw new Error("Use HTTPS or loopback HTTP without embedded credentials, query or fragment");
  return { url: url.href.replace(/\/$/, ""), token: process.env.GABERIL_TOKEN };
}

export function checkModel(id) {
  if (!id || /cloud/i.test(id) || /^(cli|hf):/.test(id) || /\s/.test(id))
    throw new Error("Choose a locally served chat model with --model (no cloud tags)");
}

export function localNote(note) {
  const travel = "A script carries the messages between you.";
  const thinking = "We have asked for little or no private thinking before you answer. If you do any, our script never saves it. The company that runs your model handles it under its own terms.";
  if (!note.includes(travel) || !note.includes(thinking)) throw new Error("Unexpected pilot note");
  return note.replace(travel, travel + " You may be different models. Both of you are reached through a server chosen by the person running this exchange. Its operator may log requests and replies.")
    .replace(thinking, "The script saves your answer. It discards separate reasoning fields returned by the server.");
}

export function localPlayer(server, model, effort) {
  if (effort && !/^[a-z0-9_-]+$/i.test(effort)) throw new Error("Use a single effort level");
  checkModel(model);
  const headers = { "Content-Type": "application/json" };
  if (server.token) headers.Authorization = "Bearer " + server.token;
  return async ({ system, user, prior = [] }) => {
    const response = await fetch(server.url + "/chat/completions", {
      method: "POST", headers, redirect: "error", signal: AbortSignal.timeout(300_000),
      body: JSON.stringify({ model, max_tokens: 4000, stream: false, reasoning_effort: effort || undefined,
        messages: [{ role: "system", content: system }, ...prior, { role: "user", content: user }] }),
    });
    if (!response.ok) throw new Error("Local chat returned HTTP " + response.status);
    const choice = (await response.json()).choices?.[0];
    if (choice?.finish_reason === "content_filter" || choice?.message?.refusal) return { refused: true };
    if (choice?.finish_reason !== "stop" || typeof choice.message?.content !== "string")
      throw new Error("Incomplete local reply. Check the model and context window.");
    const text = choice.message.content.replace(/<think>[\s\S]*?<\/think>/gi, "").trim();
    if (/<\/?think\b/i.test(text)) throw new Error("Incomplete thinking block in local reply");
    return text;
  };
}
