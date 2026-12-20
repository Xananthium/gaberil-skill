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
