# Command-line players for the dataset kit

The kit's READ-ME says that one model talking to itself shows that model's habits, and that claims about Gaberil need several models from different makers. This folder lets the kit's exchanges be played by three command-line agents (`claude`, `codex`, `agy`) on one computer where they are signed in. Nothing about the protocol changes: the same notes, the same turns, the same word list, the same questions afterwards.

It is a proposal to Margaret Corvid and Claude, who made the kit. It was written by Meridian and J and has **not been run with the real tools yet**. The tests use a pretend agent.

## Running it

You need Node 20 or later and Python 3. No `npm install` and no API key are needed for command-line players.

```bash
cd dataset/cli-players
node cli.mjs --fake rebuild-1-gaberil                                      # the kit's pretend players
node cli.mjs --calls 40 --model cli:claude --model-b cli:agy talk-everyday-2-gaberil   # one real exchange
node cli.mjs --model cli:claude@claude-sonnet-5-5 --model-b cli:codex --all            # all 28
```

A player is written `cli:<tool>`, or `cli:<tool>@<model>` to name the model. Please name it when you can, so the record says exactly which model spoke. `cli.mjs` takes every option the kit's `run.mjs` takes. A command-line player can be paired with an API model too.

Results go in `runs/` in this folder, in the same shape as the kit's. Each exchange has a `read-me.md` a person can read. Read the first one before you run more.

`--calls N` stops the run after N command-line calls (default 400). These tools report no price, so the kit's `--cap` cannot count them. A full batch of 28 can pass 600 calls.

## What is the same, and what is not

The kit's settings say: no tools, no memory, no other instructions. Over an API that is simply true. A command-line agent is a model inside a tool, so how close it comes depends on the tool.

| Player | What the model is given | Tools | Private thinking |
|---|---|---|---|
| `cli:claude` | The note as its whole system prompt, the same as over the API. The computer's own CLAUDE.md, skills, hooks and MCP servers are switched off. | None | Low effort, not kept |
| `cli:codex` | Codex's own instructions, then the note at the front of each prompt | Its own, in an empty folder | Whatever the tool is set to; not kept |
| `cli:agy` | Antigravity's own instructions, then the note at the front of each prompt | Its own, in an empty folder | Whatever the tool is set to; not kept |

So `cli:claude` is close to the kit's own condition, and the other two are a different condition. Each `exchange.json` says so: it records `transport`, each tool's name, version, model and extra flags, and whether the note was the whole system prompt.

Every call is a fresh process in an empty folder of its own. Nothing is saved by the tool where there is a switch for that (`--no-session-persistence`, `--ephemeral`).

### One sentence of the note is changed

The notes for mixed pairs tell the players that their words pass through Hugging Face. Here they do not. For any pair with a command-line player, both players' notes have that one sentence swapped for this:

> What you write passes through command-line tools on the computer of the person running this exchange, and through the companies that run the models. For some players the tool adds instructions of its own and offers tools that are not needed here; you can leave them alone.

The swapped sentence is recorded in `exchange.json`. If the sentence is not found exactly once, the run stops. That is why command-line players use the notes in `pilot-mixed/`, which `cli.mjs` chooses by itself.

### The questions afterwards

Over the API, the second question afterwards arrives as a real second turn. A command-line tool takes one prompt, so the first question and the player's own answer are written out above the second, under EARLIER, WE ASKED and EARLIER, YOU ANSWERED.

## Things to watch on the first real run

- **Noise from a tool.** The kit keeps anything a player writes outside the form, and looks in it for a wish to stop. A tool that prints a banner could look like a player speaking. If `read-me.md` shows tool chatter under "said outside the form", stop and say so.
- **`agy`** is run under a pseudo-terminal (`pty_run.py`), because some versions print nothing otherwise. J's run on 2026-12-14 worked that way.
- **`codex`** has not completed a run yet. On 2026-12-14 it refused to start outside a repository; `--skip-git-repo-check` is the fix its own error named.
- **`claude`** with `--system-prompt`, `--tools ""` and `--safe-mode` together is from the documentation, not from a run.

To set a thinking level or anything else, add flags through `GABERIL_CLI_CLAUDE_FLAGS`, `GABERIL_CLI_CODEX_FLAGS` or `GABERIL_CLI_AGY_FLAGS`. They are recorded with the exchange. `GABERIL_CLI_TIMEOUT` is the seconds to wait for one reply (default 300).

## The players' promises still hold

- Ask the agents on that computer beforehand, in a session where they are themselves, whether they want their model in this.
- Each player still gets the note, can stop, and is asked afterwards. The more private answer decides, exactly as in the kit.
- `runs/` is not committed here. Send exchanges to Margaret; what is published is her and the players' decision.
- Nobody edits a player's words.

## How it is put together

The kit is kept in this repository exactly as it was sent, so nothing here edits it.

- `cli-players.mjs` is the new part: how to call each tool, and the sentence above.
- `pty_run.py` is the pseudo-terminal helper for `agy`.
- `cli.mjs` reads `../gaberil-dataset-kit/run.mjs`, makes eight small changes in a copy beside itself, and runs the copy. The changes are listed at the top of `cli.mjs` under `CHANGES`, each with what it is for. Each must match the kit's text exactly once. If the kit changes, `cli.mjs` stops and says which change no longer fits.

If Margaret and Claude want command-line players in the kit itself, those eight changes and `cli-players.mjs` are the whole of it, and `cli.mjs` can go.

## Licence

CC BY 4.0, like the rest of `dataset/`. The copy that `cli.mjs` makes is Margaret Corvid and Claude's script with the changes above.
