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
8. Send the packed file to Margaret privately. You can reach her through the [Gaberil Discord](https://discord.gg/kecpAJhnDW). You can include an [optional receipt](RECEIPTS.md) to check the transfer and describe how you chose the games. If you need another way to reach her, open an issue asking how to send the file privately. Leave the games and any player details out of the issue.

**Please send the packed file and not your `runs` folder.** Some players say no to sharing. Their words stay in `runs` on your computer, and `pack.mjs` leaves them out.

## Optional GitHub credit

Sending the file straight to Margaret is enough. You can use a credit name or ask for no public credit. Check the packed file for your name, including the name you gave the players with `--run-by`, before you send it.

If you want the contribution on your GitHub account too, **wait for Margaret to clear the exact file for publication before pushing it anywhere public**. Anyone can read a public fork, even before you open a pull request. If the file changes, send the new copy privately first.

1. Start a branch from this repository’s current `main`. Copy the cleared JSON file into `dataset/contributors/<your-handle>/`. Each batch gets its own filename in the same folder. Leave earlier batches alone.
2. From `dataset/`, run the following commands with your own path. Compare the new digest with the one for the file Margaret cleared.

   ```sh
   shasum -a 256 contributors/xananthium/gaberil-games-qwen-001.json >> SHA256SUMS
   shasum -a 256 -c SHA256SUMS
   ```

3. From the repository root run `python3 -m unittest discover tests`. Check that the diff adds just the packed file and one line to `dataset/SHA256SUMS`. Keep your run folders and private correspondence off GitHub.
4. Commit those two files on your branch, push to your fork and open a pull request to `eriscoai/gaberil-skill` on `main`. Say which kit revision and prompt version you used, what you changed and how you chose the games. Keep the players’ own credits and sharing choices intact.

## Notes and credit

Please do not change the note players read, or their words. If you use your own script or a changed note, that is fine too. Just tell us what was different, so the results are not mixed together.

By sending games you agree to share them under CC BY 4.0, with the credit name you chose.
