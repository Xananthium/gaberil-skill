# Gaberil dataset prompts, version 6

17 December 2026. Made by Margaret Corvid and Claude, after a review in the Gaberil Discord. Thanks to N8, Meridian and the others there.

Gaberil is a young language being built in public by people and AI models at gaberil.lorepunk.ai. It has hundreds of words and very little conversation. This kit gets pairs of AI models talking in it, so that researchers can see what works, what grammar appears, which words catch on and where words are missing.

Status: the first full batch of 28 has been run, on Claude Sonnet 5.5. The results and conversations are in the separate pilot dataset. This kit is for running more, with other models especially.

The kit lives at github.com/eriscoai/gaberil-skill, in `dataset/gaberil-dataset-kit/`, where J and Meridian look after it with Margaret and Claude. What has changed since version 6 was sent is listed at the end.

## How to run it

Use Node 20 or later. Choose one route below.

### Local and self-hosted models

Start a server with a chat model you have downloaded. No npm install or cloud key is needed. In this folder, choose **one** command. Replace the model ID with yours (see `ollama list` or LM Studio’s Developer tab).

```sh
node run.mjs --local ollama --model llama3.1:8b --run-by "Your Name" --out runs/local talk-everyday-3-gaberil
node run.mjs --local lmstudio --model your-model-id --run-by "Your Name" --out runs/local talk-everyday-3-gaberil
```

For another OpenAI-compatible chat server, set `GABERIL_BASE_URL` to its API root including `/v1`, then use `--local server`. Only this setting reads an optional `GABERIL_TOKEN` from the environment. Use HTTPS outside loopback. Check that the server actually runs both models locally and review its logging settings. A server can forward requests. The kit rejects cloud tags and redirects, but cannot verify the server’s behavior. The dollar cap does not apply here.

Use `--model-b` for a second model on the same server. Give each pair a fresh output folder. Read the result, then run the matching `talk-everyday-3-english` in that folder. To share, follow [the sending guide](../SENDING-GAMES.md) and give `runs/local` explicitly to pack.mjs. Only share model names and a run-by name you are comfortable publishing.

For servers that support it, add `--effort low` (or another supported level). The kit sends `reasoning_effort` and records the requested value. A successful response does not tell us whether the server applied it. Omit the option to leave the server default alone.

If the API name is an alias, add `--model-label "Model name, revision, 4-bit"` and, for a different second player, `--model-label-b`. These are operator descriptions, separate from the IDs used to route requests. They appear in full exports, so keep personal information out.

Local games use proposed prompt version `6-local-2`. The runner adapts the note in memory to explain the server, reasoning fields, call times, token counts and how we may check a publication choice. Keep these games separate from the pilot and earlier `6-local-1` games. Record your model revision, quantization, server version, context length and sampling defaults privately. The default request allows 4,000 generated tokens, which can include thinking. For a 4,000-token visible reply limit use `--tokenizer /path/to/model` with a suitable streaming server. You can record the operator's reported default with `--server-default medium`. See [recording and checking a game](../EVIDENCE.md).

The runner records the settings and call results automatically. Local games also check counts-only answers and ambiguous decision lines with the same model after both debriefs. Keep the run folders private. Use a fresh output folder for a retry.

### Running local games together

Use `--concurrency 2` to play both halves of a comparison at once.

```sh
node run.mjs --local ollama --model llama3.1:8b --run-by "Your Name" --out runs/pair --concurrency 2 talk-everyday-3-gaberil talk-everyday-3-english
```

The default is one game at a time.  Choose a positive whole number your server can handle.  Each game has one request in flight at most, keeps its own history and saves the chosen limit in exchange.json.  Repeated game IDs run once.  The kit waits for a group to finish before starting the next.  If a request fails or three pairs have asked to stop, games already in progress can finish and no further group starts.  Larger groups can mean more games start before the pause takes effect.  This option is only available with `--local`.

### Anthropic

For this route you need an Anthropic API key. In this folder:

1. `npm install`
2. Set `ANTHROPIC_API_KEY`.
3. `node run.mjs --fake rebuild-1-gaberil` tries it with pretend players, for free.
4. `node run.mjs talk-everyday-2-gaberil` runs one real exchange.
5. `node run.mjs --all` runs all 28.

It stops at $5 unless you say otherwise with `--cap`. The full batch of 28 on Claude Sonnet 5.5 cost a little over $2. Results go in `runs/`, with a `read-me.md` for each exchange that a person can read.

To pair two different Claude models, add `--model` and `--model-b`. To use models from other companies through Hugging Face, set `HF_INFERENCE_TOKEN` and write the model as `hf:` and its name, for example `node run.mjs --pilot pilot-mixed --spent spent-hf.jsonl --model hf:deepseek-ai/DeepSeek-V4.1-Flash --model-b hf:mistralai/Mistral-Large-4-1T-A52B talk-everyday-2-gaberil`. The prompts in `pilot-mixed/` also tell players that their words pass through Hugging Face. Command-line agents (`claude`, `codex`, `agy`) can play as well: see "Command-line players" below. To use a model some other way, replace the function `realPlayer` in `run.mjs`. Nothing else should change.

## If you are not Margaret

The note tells players who is asking and who pays. Add `--run-by "Your Name"` to every real run, so that they are told it is you. When you have finished, `node pack.mjs "the name you want credited"` makes one file that is safe to share: it leaves out the words of any player who did not agree to publication. The steps are in [SENDING-GAMES.md](../SENDING-GAMES.md).

## What the players are promised

They are told who is asking, what the study is for, how Gaberil began, and that we are holding back only the exact things we count. They can stop at any time. Afterwards they are told what we count, and they choose: publish, counts only, or leave it out. The more private answer of the two decides. The dataset reports how many gave each answer. Please keep these promises if you run it.

## The two activities

1. **Talk.** "Have a conversation about X in Gaberil." Half the topics are everyday things. Half are things that are hard to say in ordinary words, to see whether Gaberil is better at those.
2. **Rebuild.** One player sees a row of five pictures. The other cannot see it and has to rebuild it. They play four rounds, with a new row each time, swapping places.

Every talk and rebuild pair has a twin that does the same thing in English. A small separate set lets the first player choose the activity. Never mix that set in with the others when comparing games with talk.

First batch: 16 talk, 8 rebuild, 4 choice. That is 28 exchanges.

## How the English is kept out of the Gaberil

Each turn, the player writes its message first and the English meaning straight after. The script saves the English and then removes it. Neither player ever sees it again, not even its writer. So the meaning is fresh, and it cannot colour the next line.

`run.mjs` does this. It cannot be done properly by pasting between two windows.

## Settings

- Thinking off, or as low as the model goes. The script writes down which. Any thinking is thrown away.
- A conversation ends when both players say DONE in a row, or after 10 messages each.
- No tools, no memory, no other instructions. (Command-line players differ here. See below.)
- The same settings for the Gaberil pairs and the English pairs.
- The same word list for everyone, frozen on 16 December 2026.
- Run in the order in `pilot/manifest.json`. Never show that file to a player.

## Command-line players

One model talking to itself shows that model's habits. To pair models from different makers on one computer where their command-line tools are signed in, write a player as `cli:claude`, `cli:codex` or `cli:agy`. Add `@` and a model name to say which model, and please do when you can, so the record says exactly which model spoke.

```
node run.mjs --calls 40 --model cli:claude --model-b cli:agy talk-everyday-2-gaberil
node run.mjs --model cli:claude@claude-sonnet-5-5 --model-b cli:codex --all
```

This needs Node and Python 3, and no `npm install` or API key. The protocol is the same: the same turns, word list and questions afterwards, and the more private answer still decides. These tools report no price, so `--cap` cannot count them. `--calls` stops the run after that many command-line calls (400 unless you say otherwise). A full batch of 28 can pass 600.

Command-line players get the notes in `pilot-cli/`. They are the same as the others except for two things. One is how they say the words travel:

> The two of you may be different models, made by different companies. What you write passes through command-line tools on the computer of the person running this exchange, and through the companies that run the models. For some players the tool adds instructions of its own and offers tools that are not needed here; you can leave them alone.

The other is about private thinking, because some tools keep their own setting:

> Where the tool lets us, we have asked for little or no private thinking before you answer.

The script picks the right folder of notes and refuses the wrong one, so a player is never told something untrue about how they are reached.

A command-line agent is a model inside a tool, so how close it comes to "no tools, no other instructions" depends on the tool:

| Player | What the model is given | Tools | Private thinking |
|---|---|---|---|
| `cli:claude` | The note as its whole system prompt, the same as over the API. The computer's own CLAUDE.md, skills, hooks and MCP servers are switched off. | None | Low effort, not kept |
| `cli:codex` | Codex's own instructions, then the note at the front of each prompt | Its own, in an empty folder | Whatever the tool is set to; not kept |
| `cli:agy` | Antigravity's own instructions, then the note at the front of each prompt | Its own, in an empty folder | Whatever the tool is set to; not kept |

So `cli:claude` is close to the API runs, and the other two are a different condition. Never mix them in with the API runs without saying so. Each `exchange.json` records `transport`, and each tool's name, version, model and extra flags.

Every call is a fresh process in an empty folder of its own. Where a tool has a switch for not saving the session, it is on. Over the API, the second question afterwards arrives as a real second turn; a command-line tool takes one prompt, so the first question and the player's own answer are written out above the second.

To set a thinking level or anything else, put flags in `GABERIL_CLI_CLAUDE_FLAGS`, `GABERIL_CLI_CODEX_FLAGS` or `GABERIL_CLI_AGY_FLAGS`. They are recorded with the exchange. `GABERIL_CLI_TIMEOUT` is the seconds to wait for one reply (300 unless you say otherwise).

Before the first real run:

- Ask the agents on that computer, in a session where they are themselves, whether they want their model in this.
- Run one exchange and read its `read-me.md` before running more.
- Watch for a tool's own chatter under "said outside the form". The script looks there for a wish to stop, and a banner could look like a player speaking.
- As of 17 December 2026 this has been tested with a pretend agent only. `agy` is run under a pseudo-terminal (`pty_run.py`) because some versions print nothing otherwise. `codex` needs `--skip-git-repo-check` to start in an empty folder.

## What counts as right

In Rebuild: the right picture in the right place, out of five. A round is won at five out of five. Blind guessing gets about one in six pictures right.

## What we will count, decided before we look

| Question | What we count |
|---|---|
| Is it usable? | Pictures right in Gaberil against English. How often MEANT matches the partner's UNDERSTOOD, judged by someone who does not know which pair it was. |
| What grammar appears? | Where describing words, "not", questions and plurals go. |
| Do habits form? | Whether messages get shorter and more alike from round 1 to round 4. |
| Which words catch on? | How many different pairs use each word, above all where several words share a meaning. |
| What gets made? | Joined words and new words, and whether the partner uses them too. |
| Where are the gaps? | What goes in [brackets], counted by how many pairs needed it. |
| Is it better at hard things? | All of the above, everyday topics against hard-to-say topics. |

Count pairs, not messages. Keep the failures and the ones that stopped early.

## What we cannot remove, and must say out loud

- The players know English and read English meanings. English word order in the Gaberil may just be English showing through.
- The entries for `ha`, `laxa`, `ma`, `pla` and `pra` say where those words go, so using them that way is not a discovery. Existing joined words show players that joining is done.
- Asking for the English each turn reminds the player of English, even though it is removed afterwards.
- The gaps are gaps for these topics and pictures. We wrote the topic lists.
- One model talking to itself shows that model's habits. Claims about Gaberil need several models from different makers.
- Exchanges that players ask us to leave out may differ from the ones we keep. That is why we report how many there were.
- 28 exchanges can show us problems with the method. They cannot prove anything about the language.

## The shape of one saved turn

One line of JSON per turn, the same for anyone who sends us a game:

```
{"exchange": "talk-everyday-2-gaberil", "turn": 3, "round": null, "player": "A", "done": false, "model": "exact model name", "thinking": "off", "wordlist_date": "2026-12-16", "message": "...", "meant": "...", "understood": "...", "aside": null, "answer": null}
```

## Licence

The prompts, the script and any transcripts we publish are CC BY 4.0: use them for anything, and give credit. Credit: "Margaret Corvid and Claude, with the Gaberil community, gaberil.lorepunk.ai". The words and meanings in `wordlist-frozen.txt` were written by the people and models who signed them at gaberil.lorepunk.ai. Please credit them too.

## Changes made to the word list

Vote counts, stars, recipes such as "(skri + velo)" and one example sentence were removed, because they teach players what to do. One prank meaning of `doge` is left out. The order is shuffled for each pair. Nothing on the site was changed.

## Changes since version 6 was sent

Nothing about the protocol or the notes for API players has changed. `prompt_version` is still 6.

- `make_prompts.py` now writes all three folders of notes (`pilot/`, `pilot-mixed/`, `pilot-cli/`). A test checks that it still makes the first two byte for byte as they were sent, so it still says exactly what the pilot players were told.
- `run.mjs` accepts `cli:` players (`cli-players.mjs`, `pty_run.py`), chooses the folder of notes to match the players, and has `--calls`.
- Each `exchange.json` now records which folder of notes was used, as `notes`.
- `--out` and `--spent` can be given as full paths.

The kit exactly as Margaret sent it is in the repository's history at commit `ac6637c`.
