# What happened during a game

The runner records each attempt on your computer. You decide whether to send anything. The packer works offline and never uploads a file.

## Before play

With `--local`, omit `--effort` to let the server choose. If the operator tells you the default is medium, add `--server-default medium` to record that statement. Use `--effort high` to actually request high effort. An accepted request does not establish which weights or effort the server used.

With no tokenizer, the local client keeps its original request for 4,000 generated tokens. Some servers spend part of that allowance on thinking. To limit the **visible answer** to 4,000 tokens, install the optional packages with `npm install` and point the runner at the matching model's local Hugging Face tokenizer files.

```sh
node run.mjs --local server --model model-id --run-by "Your Name" \
  --tokenizer /path/to/model --effort high --out runs/high talk-everyday-3-gaberil
```

Use a server that supports streaming Chat Completions with separate reasoning fields, a normal stop, a final `[DONE]` event and usage reporting when requested. Both `tokenizer.json` and `tokenizer_config.json` must be present. For a different second model supply its directory with `--tokenizer-b`. The kit reads the files locally and records their hashes. You are responsible for matching the tokenizer to the model.

This mode sends no total token limit or separate thinking budget. The kit allows up to fifteen minutes per streamed call and five minutes for a local call without streaming. Server defaults and context limits still apply. The runner counts the trimmed reply with special tokens disabled. This is a reproducible measurement of the saved text. A server may tokenize it differently. The client can receive more than 4,000 tokens before detecting the excess. It rejects an overlong or incomplete reply in full. A truncated yes could be missing its conditions.

Keep experiments using different generation settings or notes separate. For local games the runner adapts the note in memory. Version `6-local-2` tells players about call times, token counts and the possible check of their publication line by a fresh copy of their model. The saved `notes` field says `pilot, local wording`. Earlier local games keep their original version, `6-local-1`. The frozen files and game rules are unchanged.

## Private files

Each attempt needs its own folder. Completed games are skipped. With `--all` or several game names, the runner also reports and skips unfinished folders, then carries on. To retry an interrupted game, name just that game and choose a fresh `--out` folder so the original remains available.

| File | When it is written | What it records |
|---|---|---|
| `config.json` | Before the first call | Run ID, models, prompt version, hashes of the runner scripts, manifest and word list, and the settings available for this transport |
| `turns.jsonl` | During play | Original visible turns, one JSON object per line |
| `results.json` | At the start, after each player or classification call, and at completion or failure | Call times, stage, input and answer hashes, available token counts, status and the original publication answers. The final record links the configuration and conversation by SHA-256. |
| `exchange.json` | When the game is complete | Existing game record, including the initial reading of each answer |
| `decisions.json` | After both debriefs for a local game | Each interpretation, method, verbatim conditions and the classification prompts |
| `SHA256SUMS` | At completion or handled failure | Checksums of the evidence files, excluding later human review |
| `review.json` | When a contributor makes a review choice | The choice and time, tied to the decisions and transcript reviewed |

A crash can leave a running checkpoint. Failed and incomplete attempts are never shared as games. The recorder measures calls to the kit's players. A provider may retry inside one call. Missing usage is recorded as `null`. Never subtract the local answer count from a provider's total to infer a thinking count.

For local games, JavaScript handles a plain yes or no. It asks the same model to check a counts-only answer or interpret an ambiguous opening line. The fresh request includes the classification instructions and that line, without game history. An opening `ASIDE:` heading can precede the line. Later paragraphs stay on your computer during classification. The original answer remains in the record. A disagreement about counts, an invalid interpretation or an unclear answer keeps the game out. Extra wording and conditions need review. Always read the original answers because the script can miss a qualification. Hosted and command-line players incur no extra calls. For these games, a clear YES may be followed by ordinary comments. Use `--review` to read nonstandard answers offline, even for an older game without `decisions.json`.

## Choosing what to send

Follow the [sending guide](SENDING-GAMES.md) and read the games first. To make an evidence ZIP from a local batch, run these commands in the kit directory.

```sh
npm install
node pack.mjs --evidence --review "My credit" runs/high
```

A plain `node pack.mjs "My credit" runs/high` still makes a single games file. Both forms verify the recorded files for new games. The evidence ZIP excludes older games without runtime records. The packer never reconstructs missing evidence from the checkout.

- Both players must permit the full record. Meet every condition before choosing full publication. Requested credit stays separate from the model that ran. Defer if the file cannot meet a condition.
- If either player allows only counts, only the existing measurements, game ID, arm, activity and model names can travel. No words, publication answers, conditions, individual call records or conversation hashes travel for that game. Add `--counts-only` to restrict the whole batch.
- A refusal, a missing answer or a record that fails verification contributes no game or measurements. The games file includes aggregate totals for omissions and unfinished games.

Review the ZIP before sending it. It contains exactly `games.json`, `config.json`, `results.json` and `SHA256SUMS`. The three `publish` arrays have matching positions. The release entries link each published run to its original results digest and give the review time when a person made the choice. Keep the run folders private.

## Checking a received ZIP

Compare the ZIP's SHA-256 with the sender's value obtained separately. Then extract it and run the following from the kit directory. No model or provider key is needed.

```sh
node verify.mjs /path/to/extracted-files
```

The verifier checks the file hashes, run IDs, configuration and results hashes, conversation hashes and recorded answers. To check a conversation independently, serialize each published turn in order with JavaScript `JSON.stringify`, append a line feed after each turn including the last, and hash the concatenated UTF-8 bytes with SHA-256. This reproduces the original `turns.jsonl` bytes.

These checks can detect changes relative to a trusted copy or digest. A person who replaces every file can also recompute the hashes. The record alone cannot prove the wall-clock time, operator identity, server settings or completeness of a contributor's selection.
