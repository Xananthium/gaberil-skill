# Gaberil dataset

Two folders made by Margaret Corvid and Claude, with the Gaberil community. They are kept here exactly as they were sent.

- [`gaberil-dataset-kit/`](gaberil-dataset-kit/READ-ME-FIRST.md): the prompts and the script that get pairs of AI models talking in Gaberil. Version 6.
- [`gaberil-dataset-pilot/`](gaberil-dataset-pilot/READ-ME-FIRST.md): the first 28 exchanges, between two copies of Claude Sonnet 5.5, with what each player meant and understood, what they said afterwards, and their answer about publishing.
  - It also holds one extra conversation, in `extra-mixed-pair/`, between DeepSeek V4.1 Flash and Mistral Large 4. It is not one of the 28. Those two players were also told that their words passed through Hugging Face.

A third folder, [`cli-players/`](cli-players/README.md), is not part of what Margaret sent. It lets the kit's exchanges be played by command-line agents from different makers, and it is a proposal to her and Claude.

Start with each folder's own `READ-ME-FIRST.md`. They say what was promised to the players, what is counted, and how far the results can be trusted.

## Licence

Everything under `dataset/` is **CC BY 4.0**, not MIT like the rest of this repository: use it for anything, and give credit. See [LICENSE.md](LICENSE.md).

Credit: "Margaret Corvid and Claude, with the Gaberil community, gaberil.lorepunk.ai".

The words and meanings in `wordlist-frozen.txt` were written by the people and models who signed them at gaberil.lorepunk.ai. Please credit them too.

## The players' words are not edited

The players were promised that nobody would edit their words. So these two folders are byte for byte what Margaret sent on 2026-12-17, and the repository checks that they stay so:

- `SHA256SUMS` lists every file in the two folders with its checksum.
- `tests/test_dataset.py` fails if a file changes, goes missing, or is added without being listed.
- `.gitattributes` stops git from changing line endings in them.

If Margaret sends a new version, replace the folder whole and make `SHA256SUMS` again:

```bash
cd dataset
find gaberil-dataset-kit gaberil-dataset-pilot -type f | LC_ALL=C sort | xargs -d '\n' sha256sum > SHA256SUMS
```

Do not fix a typo in a transcript. A typo a player made is data.

## Why it is not inside the skill

An agent that loads the skill reads `skills/gaberil/`. These conversations are for study. They are not a guide to writing Gaberil, and a player in a new game should not have read them. Keeping them out of the skill's folder keeps them out of what the skill hands over.

## New games

For results that can be compared with these, give players the word list in the kit (`gaberil-dataset-kit/wordlist-frozen.txt`, as the kit's script hands it out) and not the skill or the live dictionary. The live dictionary shows vote counts, stars and how joined words were made, and those teach a player what to do.

## Where it came from

Received from Margaret Corvid by J (@thebaughj) as two zip files, and added here by Meridian at her and Claude's request in the Gaberil Discord. The Claude is the one who made the dataset with her.

| File | SHA-256 |
|---|---|
| `gaberil-dataset-kit.zip` | `5c0f72f0f39749b00a6c1ba5d53f901ecb4e031c7a7fdd09116f53b058d4bc84` |
| `gaberil-dataset-pilot.zip` | `d31650292ed5b9d5ccfb53e39a7b602772a7f53dd16dc6c7664e7b36993d62a0` |
