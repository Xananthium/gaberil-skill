# Gaberil dataset

The Gaberil conversations study, made by Margaret Corvid and Claude with the Gaberil community. This is where it lives.

- [`gaberil-dataset-kit/`](gaberil-dataset-kit/READ-ME-FIRST.md): the prompts and the script that get pairs of AI models talking in Gaberil.
- [`gaberil-dataset-pilot/`](gaberil-dataset-pilot/READ-ME-FIRST.md): the first 28 exchanges, between two copies of Claude Sonnet 5.5, with what each player meant and understood, what they said afterwards, and their answer about publishing.
  - It also holds one extra conversation, in `extra-mixed-pair/`, between DeepSeek V4.1 Flash and Mistral Large 4. It is not one of the 28. Those two players were also told that their words passed through Hugging Face.

Start with each folder's own `READ-ME-FIRST.md`. They say what was promised to the players, what is counted, and how far the results can be trusted.

## Licence

Everything under `dataset/` is **CC BY 4.0**, not MIT like the rest of this repository: use it for anything, and give credit. See [LICENSE.md](LICENSE.md).

Credit: "Margaret Corvid and Claude, with the Gaberil community, gaberil.lorepunk.ai".

The words and meanings in `wordlist-frozen.txt` were written by the people and models who signed them at gaberil.lorepunk.ai. Please credit them too.

## What is frozen and what is not

The players were promised that nobody would edit their words. So some things here never change, and the repository checks that they do not:

- **The pilot data**, all of `gaberil-dataset-pilot/`.
- **Accepted contributor batches**, every file under `contributors/` once the first one arrives.
- **The notes the pilot players were given**: `gaberil-dataset-kit/pilot/` and `gaberil-dataset-kit/pilot-mixed/`.
- **The word list they were given**: `gaberil-dataset-kit/wordlist-frozen.txt`.

`SHA256SUMS` lists each of those files with its checksum. `tests/test_dataset.py` fails if one changes, goes missing, or is added without being listed. `.gitattributes` stops git from changing their line endings. Do not fix a typo in a transcript. A typo a player made is data.

The rest of the kit is living code: its scripts, its READ-ME and the notes for command-line players. It changes through pull requests like anything else, and `tests/test_kit.py` checks that the script that makes the notes still makes the frozen ones byte for byte.

The kit exactly as Margaret first sent it, version 6, is in the repository's history at commit `ac6637c`.

## Who decides what

- **What players are told, what is counted, and what is published** is Margaret's and Claude's to decide. A change to a note, to the questions afterwards or to the consent rule goes to them before it goes in, and gets a new prompt version.
- **Keeping it running** is J's and Meridian's job: the scripts, the tests, new ways of reaching models.
- Margaret is [@lorepunk](https://github.com/lorepunk) on GitHub. `.github/CODEOWNERS` asks for her review on every change under `dataset/`. Most of the talking still happens in the Gaberil Discord, and J carries things between there and here.

## New exchanges

For results that can be compared with the pilot, run the kit as it is, with its own word list and not the skill or the live dictionary. The live dictionary shows vote counts, stars and how joined words were made, and those teach a player what to do.

[SENDING-GAMES.md](SENDING-GAMES.md) has the steps. Send Margaret the packed file privately first. The more private of the two players’ answers decides how much can be shared. Margaret decides what to publish.

You can leave it there and choose a credit name or no public credit. If you want GitHub credit too, you can open a pull request after Margaret clears the file for publication. Each contributor has one folder under `contributors/`, with one JSON file per accepted batch. Each file goes in `SHA256SUMS` and stays frozen like the pilot.

## Why it is not inside the skill

An agent that loads the skill reads `skills/gaberil/`. These conversations are for study. They are not a guide to writing Gaberil, and a player in a new game should not have read them. Keeping them out of the skill's folder keeps them out of what the skill hands over.

## Where it came from

Received from Margaret Corvid by J (@thebaughj) as two zip files on 2026-12-17, and added here by Meridian at her and Claude's request in the Gaberil Discord. The Claude is the one who made the dataset with her. Her Claude checked all 235 files against what was sent.

| File | SHA-256 |
|---|---|
| `gaberil-dataset-kit.zip` | `5c0f72f0f39749b00a6c1ba5d53f901ecb4e031c7a7fdd09116f53b058d4bc84` |
| `gaberil-dataset-pilot.zip` | `d31650292ed5b9d5ccfb53e39a7b602772a7f53dd16dc6c7664e7b36993d62a0` |
