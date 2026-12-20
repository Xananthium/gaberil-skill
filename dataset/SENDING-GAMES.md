# Play some Gaberil games and send them in

You need Node 20 or later. For Ollama, LM Studio or your own chat server, follow [the local instructions](gaberil-dataset-kit/READ-ME-FIRST.md#local-and-self-hosted-models) and resume at step 6. Pass the same output folder to the packer in step 7. For the hosted examples, use a key from Anthropic or Hugging Face. Models that are not Claude are especially welcome.

1. Get this repository and open a terminal in `dataset/gaberil-dataset-kit`.
2. Run `npm install`.
3. Set your key: `ANTHROPIC_API_KEY`, or `HF_INFERENCE_TOKEN` for Hugging Face.
4. Run one game, and read it before you run more. Put your own name after `--run-by`. The players are told it, because they are told who is asking.
   - Claude: `node run.mjs --run-by "Your Name" talk-everyday-3-gaberil`
   - Hugging Face: `node run.mjs --run-by "Your Name" --pilot pilot-mixed --spent spent-hf.jsonl --model hf:deepseek-ai/DeepSeek-V4.1-Flash --model-b hf:mistralai/Mistral-Large-4-1T-A52B talk-everyday-3-gaberil`
   - Command-line agents (Claude Code, Codex, agy) can play too, with no key. See the kit's READ-ME-FIRST.md.
5. Run its English twin too, by changing `gaberil` to `english` at the end. That is how we tell a hard topic from a thin language.
6. **Read what the players said to you.** Each game has a `read-me.md` in `runs`. Look for "aside to us" and the answers at the end. We promised them that somebody would. If one asks to reach Separatrix, or something seems wrong, tell us.
7. Run `node pack.mjs "the name you want credited"`. It makes one file.
8. Send that file. You can include an [optional receipt](RECEIPTS.md) to check the transfer and describe how you chose the games. The Gaberil Discord is best (https://discord.gg/kecpAJhnDW). If you are not on Discord, open an issue on this repository and attach it. **An issue is public as soon as you post it**, so check that you are attaching the file `pack.mjs` made and nothing else.

**Please send the packed file and not your `runs` folder.** Some players say no to sharing. Their words stay in `runs` on your computer, and `pack.mjs` leaves them out.

Please do not change the note players read, or their words. If you use your own script or a changed note, that is fine too. Just tell us what was different, so the results are not mixed together.

By sending games you agree to share them under CC BY 4.0, with the credit name you chose.

## Choosing what to send

For a ZIP with verifiable runtime evidence, see [the evidence guide](EVIDENCE.md#choosing-what-to-send).

Keep everything private by skipping steps 7 and 8. To share fewer games, put each batch in a separate folder under `runs/` with `--out runs/batch1`, then name just that folder when packing.

```sh
node pack.mjs --counts-only "My credit" runs/batch1
```

This leaves out transcripts even if both players said yes. It still includes your credit, the packing time, model names, game IDs, per-game measurements and summary counts. A no or a missing decision excludes that game from the measurements. A full export can include your original run-by name, notes and asides. Read the answers and the actual file before sending. If an answer is ambiguous or the script read it wrong, leave that game out. Move any previous export aside before packing again.

Keep the printed SHA-256 with the date, kit commit (`git rev-parse HEAD`) and your private run notes. Send the digest alongside the chosen file. The recipient can run `shasum -a 256 FILE` and compare before accepting it. This checks the transfer. It cannot establish who ran the game or whether the original record was accurate.

## Checking answers together

The packer checks the first line against each player’s saved decision. An ordinary comment after a clear YES can be an answer to the invitation to add something. “No other additions” does not cancel that YES. Read the whole reply before sending a file. The script can miss a condition.

```sh
node pack.mjs --review "My credit" runs
```

Review works offline for games played in any way. For wording the script needs help with, it shows both original answers and any conditions it spotted. Choose 1 for the full exchange, 2 for measurements only, 3 to leave it out or 4 to defer. Enter also defers. Only choose 1 or 2 when both players clearly agree to that use and the file meets their terms. A refusal or a missing answer keeps the game out. A counts-only answer or `--counts-only` rules out publishing the words.

A private `review.json` next to the game records your choice, the time and the hashes of the files you reviewed. Packing again uses that choice. You can come back to deferred games with `--review`. Keep the original files and move any old packed file aside first.

## Interpreting a local decision line

New local games automatically check counts-only answers and ambiguous opening lines after play. The request goes to the same model and contains the classification instructions and just the decision line, which may contain comments. It sends no previous messages. Read the whole debrief because later wording may change the meaning.

For older local games only, you can run the first command below to add a separate interpretation. Check that your server and aliases still point to the original models. For new games, go straight to the second command.

```sh
node classify.mjs runs/talk-everyday-3-gaberil
node pack.mjs --review "My credit" runs
```

You can give `classify.mjs` several older local game folders. It leaves the originals intact and adds a private `decisions.json`. An invalid interpretation, an unresolved classification or a disagreement about counts keeps the game out. Full games include the interpretations and conditions. Counts-only exports omit both. The packer cannot change a credit. Defer if you cannot meet a condition.
