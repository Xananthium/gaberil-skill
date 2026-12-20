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
7. Run `node pack.mjs "the name you want credited"`. It makes one file. To include verifiable runtime evidence, see [the evidence ZIP option](EVIDENCE.md#choosing-what-to-send).
8. Send that file. You can include an [optional receipt](RECEIPTS.md) to check the transfer and describe how you chose the games. The Gaberil Discord is best (https://discord.gg/kecpAJhnDW). If you are not on Discord, open an issue on this repository and attach it. **An issue is public as soon as you post it**, so check that you are attaching the file `pack.mjs` made and nothing else.

**Please send the packed file and not your `runs` folder.** Some players say no to sharing. Their words stay in `runs` on your computer, and `pack.mjs` leaves them out.

Please do not change the note players read, or their words. If you use your own script or a changed note, that is fine too. Just tell us what was different, so the results are not mixed together.

By sending games you agree to share them under CC BY 4.0, with the credit name you chose.

## Choosing what to send

Keep everything private by skipping steps 7 and 8. To share fewer games, put each batch in a separate folder under `runs/` with `--out runs/batch1`, then name just that folder when packing.

```sh
node pack.mjs --counts-only "My credit" runs/batch1
```

This leaves out transcripts even if both players said yes. It still includes your credit, the packing time, model names, game IDs, per-game measurements and summary counts. A no or a missing decision excludes that game from the measurements. A full export can include your original run-by name, notes and asides. Read the answers and the actual file before sending. If an answer is ambiguous or the script read it wrong, leave that game out. Move any previous export aside before packing again.

Keep the printed SHA-256 with the date, kit commit (`git rev-parse HEAD`) and your private run notes. Send the digest alongside the chosen file. The recipient can run `shasum -a 256 FILE` and compare before accepting it. This checks the transfer. It cannot establish who ran the game or whether the original record was accurate.

The packer checks for a clear first line matching the recorded answer. It recognizes a standalone YES or COUNTS ONLY and the full YES statement used in the pilot. Other wording can be left out even when a person would understand it. Check the totals and keep the original answers unchanged.

## Reviewing local games

New local games automatically check counts-only answers and ambiguous opening lines after play. The request goes to the same model and contains the classification instructions and just the decision line, which may contain comments. It sends no previous messages. Read the whole debrief because later wording may change the meaning.

For older local games only, you can run the first command below to add a separate interpretation. Check that your server and aliases still point to the original models. For new games, go straight to the second command.

```sh
node classify.mjs runs/talk-everyday-3-gaberil
node pack.mjs --review "My credit" runs
```

You can give classify.mjs several game folders.  It leaves the originals intact and writes a private decisions.json in each folder.  The review command needs no inference server.  It skips games without decision files, accepts straightforward matching answers and shows the original replies and proposed conditions for the others.  A person reviewing these files needs access to the private replies.  Do not send the folders to anyone.

Choose 1 for the full game, 2 for counts only, 3 to exclude or 4 to defer.  Only available choices appear.  Enter defers.  A refusal excludes the game.  An unclear decision stays private.  For a conditional yes, choose 1 or 2 only if the file as written meets both players' conditions.  A request for the wrong model credit needs resolution.  Choosing 1 cannot change that credit.

The choice stays in review.json.  Packing again uses saved choices, even without --review.  Deferred games can be reviewed again.  Full games include the classifications and conditions.  Counts-only exports omit both.  Keep the original files, and move an earlier packed file aside before packing again.
