# An optional receipt for a batch of games

Follow [Sending games](SENDING-GAMES.md) through packing.  Read the file you plan to send.  If you want a receipt, run these commands in the kit folder, substituting your own filename.

```sh
node receipt.mjs make gaberil-games-sam.json --selection examples
node receipt.mjs verify gaberil-games-sam.json
```

The first command writes `gaberil-games-sam.json.receipt.json` beside the games file.  It refuses to overwrite an earlier receipt.  Review both files before sending them together.  The recipient can put them in the same folder and run the second command too.  Keep the original files if you need to compare copies later.

The receipt records a SHA-256 digest of the exact games file, its packing time and the number of games shared in full or as counts.  It lists the distinct prompt versions, note folders and word list digests recorded in fully shared games.  A missing value appears as `null`.  Counts-only games contribute to the totals without adding protocol details.  The command never opens your runs folder.

## What you can tell us

Every option below is voluntary.  Leave any of them off to say nothing about it.

- `--selection all` means you chose the whole run, subject to the players' sharing decisions.  Use `random` for a random sample you drew, `question` for games chosen to investigate a particular question or `examples` for individual games you found interesting.  This describes how you chose.  The command does no sampling.
- `--commit` takes the full kit commit ID you recorded with `git rev-parse HEAD` when you ran the games.  Omit it if you used several revisions or don't know.  Mention local changes separately.
- `--hardware "one 24 GB GPU"` adds the words you supply.  Leave out machine names, addresses and personal details.

Verification recomputes the digest and summary from the games file.  Even a change in spacing changes the digest.  A match tells you the file agrees with the receipt you have.  Someone could replace both.  The contributor's statements are outside that check, and a match cannot establish who played, whether the sample was complete or whether the players agreed.  Read their answers before sending.
