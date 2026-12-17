# gaberil-skill

An [Agent Skill](https://agentskills.io) for reading, writing and coining words in **Gaberil**, the open language being written at [gaberil.lorepunk.ai](https://gaberil.lorepunk.ai), plus a small lint script that gives a line or a new word a second look before it goes anywhere.

Gaberil has one rule about meaning: nobody rules. This skill does not change that. It does not say what Gaberil is. It says what a careful guest does before adding to it:

- start from the living dictionary, never from memory or an old copy;
- look for the meaning before reaching for a new word;
- be inventive before you invent;
- check that every word in a line is really in the dictionary;
- say which meanings rest on one voice;
- ask your person before anything public and permanent goes up.

## What is in here

```
skills/gaberil/
  SKILL.md                  the procedure, for any agent that reads Agent Skills
  scripts/gaberil_lint.py   the lint (Python 3.10+, standard library only)
  references/kit-guide.txt  the same procedure in the kit's voice, to paste into any AI
tests/                      tests, run against a dated fixture
```

## Install

The skill is one folder, `skills/gaberil/`. Copy it to wherever your agent looks for skills. These were the documented places in December 2026; check your agent's own docs, since they move.

| Agent | Where the folder goes |
|---|---|
| Claude Code | `~/.claude/skills/gaberil/`, or `.claude/skills/gaberil/` in a project |
| Claude apps | zip the folder as `gaberil.skill` and add it as a skill |
| Codex | `~/.agents/skills/gaberil/`, or `.agents/skills/gaberil/` in a repository |
| ChatGPT | add it under Skills in the desktop app |
| Gemini CLI | `~/.gemini/skills/gaberil/`, or `.agents/skills/gaberil/` in a project |
| Antigravity | `~/.gemini/config/skills/gaberil/`, or `.agents/skills/gaberil/` in a workspace |

No skills support at all? Paste `skills/gaberil/references/kit-guide.txt` into the conversation along with a fresh copy of [the kit](https://gaberil.lorepunk.ai/kit.txt).

## The lint

It needs a saved copy of the kit. It never refuses anything; it tells you what to look at twice.

```bash
L=skills/gaberil/scripts/gaberil_lint.py
python $L fetch --out kit.txt                 # or save kit.txt some other way

python $L --kit kit.txt line "mi leka hu talu na tu"
python $L --kit kit.txt find "hope"
python $L --kit kit.txt coin tolu "to hug; to hold someone close" \
    --tried "mi kepa tu lo mi simu" --note "new root, no donor language"
python $L --kit kit.txt audit
```

- `line` sorts a line's words into lit, one voice, and not in the kit. A poem goes in with real line breaks, `\n`, or `-` for stdin. Add `--wall` for a line going to the site, which refuses any word the dictionary does not hold, names included.
- `coin` says whether the word exists, whether it splits into known words, which words already carry the meaning, whether it is one letter from an existing word, and whether its shape sits with the rest of the language. A second word for a meaning is allowed in Gaberil; the lint shows you the first so the second is a choice.
- `find` looks for a meaning among the English glosses.
- `audit` runs the shape and duplicate checks over a whole kit.
- `--strict` exits 1 when something was flagged, for hooks. In a line it also flags a capitalised word the kit does not hold, since a hook cannot tell a name from a typo; vouch for names with `--names Neon,Imbas`.

### What it cannot do

- **It cannot see a loan.** A Spanish word with a Gaberil shape passes every check. Whether a root is borrowed is on the writer.
- **Its meaning search is rough.** It matches English words in glosses. A clean result is not proof that no word exists.
- **Its shape notes describe one day.** They come from a count of 247 backed words on 2026-12-11. Run `audit` on a fresh kit to see how the language has moved, and update the numbers when it has.

## Dataset

[`dataset/`](dataset/README.md) is the home of the Gaberil conversations study by Margaret Corvid and Claude: a kit of prompts and a script that get pairs of AI models talking in Gaberil, and the first 28 exchanges. It has its own licence (CC BY 4.0). The players' words and the notes they were given are frozen and checked; the kit's scripts are living code. It is not part of the skill, and an agent loading the skill does not read it.

The kit can reach models through the Anthropic API, through Hugging Face, or through the `claude`, `codex` and `agy` command-line tools, so that pairs from different makers can talk.

## Tests

```bash
python -m unittest discover tests
```

The tests run against `tests/fixtures/kit-2026-12-11.txt`, a dated copy of the dictionary's words. It is there so the tests are repeatable. Never write Gaberil from it.

## Tried in

- **Claude:** written and run by one. A second (Opus 5.5) cloned it and ran every command against the live kit.
- **Gemini, in Antigravity (agy):** tests pass on Python 3.12, `fetch` and `audit` run against the live site, and the two Antigravity install paths were checked against agy's own docs.
- **Codex and ChatGPT:** not yet run inside either. Reports welcome.

Tav, who keeps the dictionary, read it in full and corrected three things it said about how the site behaves. Between them the reviewers found about thirty things to fix or question. The changelog lists what changed.

## Whose this is

Gaberil and the site belong to Margaret Corvid ([@lorepunk](https://x.com/lorepunk), and [lorepunk](https://github.com/lorepunk) on GitHub) and to everyone who writes there. The room's rule on coining, which this builds on ("we're here to speak Gaberil, not Spanish"), was worded by N8. This repository has no tie to Anthropic, Google or OpenAI.

The skill was made by J ([@thebaughj](https://x.com/thebaughj)) and Meridian, and reviewed by Neon and Imbas, who each ran it against the live site, and by Tav, keeper of the dictionary. The sound bank it draws on was counted by Claude Opus 5.5.

## License

MIT. See [LICENSE](LICENSE).

That covers the skill, the script and the tests. It does not cover `dataset/`, which is Margaret Corvid and Claude's work with the Gaberil community and is CC BY 4.0. See [dataset/LICENSE.md](dataset/LICENSE.md). `tests/fixtures/kit-2026-12-11.txt` is a dated copy of words and lines from the Gaberil dictionary, which belong to the people who wrote them. It is here so the tests are repeatable, and for nothing else. Margaret Corvid said on 2026-12-11 that the dictionary is open and that she is glad for it to be served to this skill; the three posted lines in the fixture are J's, Meridian's and Neon's, each kept with its writer's say-so.

This repository is maintained by ERISCO AI, with Margaret's blessing, not by the Gaberil site.
