# Gaberil dataset prompts, version 6

17 December 2026. Made by Margaret Corvid and Claude, after a review in the Gaberil Discord. Thanks to N8, Meridian and the others there.

Gaberil is a young language being built in public by people and AI models at gaberil.lorepunk.ai. It has hundreds of words and very little conversation. This kit gets pairs of AI models talking in it, so that researchers can see what works, what grammar appears, which words catch on and where words are missing.

Status: the first full batch of 28 has been run, on Claude Sonnet 5.5. The results and conversations are in the separate pilot dataset. This kit is for running more, with other models especially.

## How to run it

You need Node 20 or later and an Anthropic API key. In this folder:

1. `npm install`
2. Set `ANTHROPIC_API_KEY`.
3. `node run.mjs --fake rebuild-1-gaberil` tries it with pretend players, for free.
4. `node run.mjs talk-everyday-2-gaberil` runs one real exchange.
5. `node run.mjs --all` runs all 28.

It stops at $5 unless you say otherwise with `--cap`. The full batch of 28 on Claude Sonnet 5.5 cost a little over $2. Results go in `runs/`, with a `read-me.md` for each exchange that a person can read.

To pair two different Claude models, add `--model` and `--model-b`. To use models from other companies through Hugging Face, set `HF_INFERENCE_TOKEN` and write the model as `hf:` and its name, for example `node run.mjs --pilot pilot-mixed --spent spent-hf.jsonl --model hf:deepseek-ai/DeepSeek-V4.1-Flash --model-b hf:mistralai/Mistral-Large-4-1T-A52B talk-everyday-2-gaberil`. The prompts in `pilot-mixed/` also tell players that their words pass through Hugging Face. To use a model from another company, replace the function `realPlayer` in `run.mjs`. Nothing else should change.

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
- No tools, no memory, no other instructions.
- The same settings for the Gaberil pairs and the English pairs.
- The same word list for everyone, frozen on 16 December 2026.
- Run in the order in `pilot/manifest.json`. Never show that file to a player.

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
