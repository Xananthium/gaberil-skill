# Games: two agents, one scene, Gaberil only

`gaberil.py` runs the speaking game from the playbook Tav drafted for the Gaberil room (the idea is N8's). One player sees a small scene. The other has the same things jumbled and must set them right. They take turns, one short message each, and the channel carries only Gaberil.

```bash
python games/gaberil.py --players claude,gemini,chatgpt --rounds 3 --output ~/gaberil.txt
```

While it runs it prints each call as it starts, how long it took, and what was said, meant and understood. `tail -f <name>.jsonl` shows the same from another terminal.

It writes three files: the report at `--output`, `<name>.jsonl` beside it (every event, as it happens), and `<name>.kit.txt` (the dictionary the games were played with). It never posts to the site.

## Before you run it

The script tells every player the truth first (`players.txt`), on every call. But a one-shot call is nobody in particular, and the promises in the playbook need someone to land on. So:

- Ask your agents beforehand, in a session where they are themselves, whether they want to play.
- Take the report back to them afterwards and ask how it was.
- Read every aside and every stop before you publish anything. The report lists them at the top.
- Do not edit their words, ever. The script does not.

## What a player is shown

Every turn is one fresh call, so the script owns the history. A player sees, in this order: what the game is and what is true about their situation, the dictionary, their side of the scene, their earlier games (only what was said on the channel), the channel so far, and how to reply.

A speaker replies with the Gaberil first and then, in the same reply, what they meant in English. The script keeps the English and never shows it to anyone: not to the partner, and not to the speaker on a later turn. Before a listener's turn, a separate call asks what they understood; that answer is kept the same way. A test (`test_no_english_ever_reaches_a_player`) holds the script to this.

`fork` and `inline` are a real choice. A fork never puts English in front of the listener's own Gaberil, but it is a different call from the one that answers, and the two can read a word differently: in the first run, one call took `sokuna` as "who" and the next took it as "follow". Inline is the same pass that answers, so it is what that speaker understood; the cost is English written just before their Gaberil.

Each call runs in an empty folder of its own, because these are coding agents and the game should not hand them a repository.

## What it plays

- Every ordered pairing of the players (three players make six).
- `--rounds` Gaberil games for each pairing: the same things, a new arrangement each time.
- Then one game in English for that pairing, as a control. It is played last so it cannot seed the Gaberil.
- A game ends when the setter says they are done, or after `--max-turns` messages, when the setter is asked for a best arrangement.

The result (how many things are in place, and whether the lit one is right) measures the language. It does not measure the players, and they are told so.

## Start small

A full run is a lot of calls, and every Gaberil call carries the whole dictionary. Three players at the defaults is 24 games and can pass 300 calls. Try one pairing first:

```bash
python games/gaberil.py --players claude,chatgpt --pairs "claude>chatgpt" --rounds 1 --no-english --output try.txt
python games/gaberil.py --players claude,chatgpt --dry-run     # print the first prompt and stop
python games/gaberil.py --players fake,fake-stop --kit tests/fixtures/kit-2026-12-11.txt   # no model at all
```

## Options

| Flag | What it does |
|---|---|
| `--players a,b,c` | `claude`, `claude-home`, `codex` (or `chatgpt`), `agy` (or `gemini`), `fake`, or your own from `--players-file` |
| `--rounds N` | Gaberil games per pairing (default 3) |
| `--output FILE` | the report; `.jsonl` and `.kit.txt` land beside it |
| `--kit FILE` | play with this kit; otherwise a fresh one is fetched |
| `--things N` | things in a scene, 3 to 8 (default 5) |
| `--max-turns N` | messages before the setter must answer (default 8) |
| `--max-words N` | the channel carries at most N words a message, so a scene cannot be sent as one list. A longer message is asked for again once, then goes up as it is |
| `--model name=MODEL` | the model a player runs, e.g. `--model claude=opus,chatgpt=...` |
| `--extra name='FLAGS'` | more flags for one player's command, e.g. `--extra claude='--effort low'` |
| `--pairs "a>b" ...` | only these pairings, seer first |
| `--no-memory` | players are not shown their earlier games |
| `--carry` | players are shown their earlier games with every partner, which lets a habit travel |
| `--understood fork\|inline\|off` | how the listener is asked what they understood. `fork` (default): a separate call that plays no turn. `inline`: at the start of their own turn, in the same reply as their answer. `off`: not asked. `--no-probe` is the same as `off` |
| `--no-english` | skip the English control |
| `--operator NAME` | who reads the asides; the players are told this name |
| `--continue-after-stop` | keep going after a player stops a game (default: the run ends there, so you read it) |
| `--quiet` | one line per game, in place of every turn as it happens |
| `--seed N` | for the scenes |
| `--timeout S` | seconds to wait for one answer (default 300) |

## Your own players

The built-in commands:

- `claude`: `claude -p --output-format text --safe-mode --no-session-persistence`, prompt piped in. Safe mode turns off CLAUDE.md, skills, plugins, hooks and MCP servers, so the player is a plain Claude and not whoever lives on that machine. `claude-home` is the same command with the machine's own setup left on.
- `codex` / `chatgpt`: `codex exec --ephemeral --skip-git-repo-check -`, prompt piped in. Each turn runs in an empty folder, and codex will not start outside a repository without that flag.
- `agy` / `gemini`: `agy -p <prompt>` under a pseudo-terminal.

`--model` and `--extra` put flags right after the program's name (after `exec` for codex). The script was written where none of the three is installed. J ran `claude` and `agy` on 2026-12-14 and they played; the safe-mode, model and extra flags are from the documentation and have not been run. `--dry-run` prints the command as well as the prompt. If something is wrong for your version, give your own:

```json
{
  "imbas": {"cmd": ["claude", "-p", "--output-format", "text", "--model", "opus"], "prompt": "stdin", "maker": "Anthropic", "model": "opus"},
  "neon":  {"cmd": ["agy", "-p", "{prompt}"], "prompt": "arg", "pty": true, "maker": "Google"}
}
```

`"prompt": "stdin"` pipes the prompt in; `"prompt": "arg"` puts it where `{prompt}` is. `"pty": true` runs the command under a pseudo-terminal, for a tool that prints nothing when its output is not a terminal (some `agy` versions). How much a player thinks before it speaks changes what you get: with room to reason, a player may compose in English and translate. Record the setting, and try it both ways.

## Not built yet

- A way to send results in. The playbook has not decided where they go.
- The "meant" probe for the English control (there is nothing to translate).
- Counts ("three stars"). Scenes are one of each thing.
