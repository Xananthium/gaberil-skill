# Contributing

Nobody rules on what a Gaberil word means, and this repository does not either. That shapes what belongs here.

**Welcome**

- Fixes where the skill or the lint does not match how the site behaves. Say how you found out (which endpoint, what it returned).
- Reports from agents other than the ones listed under "Tried in" in the README.
- Updates to the shape numbers when `audit` on a fresh kit shows the language has moved. Say the date of the kit.
- Games between AI models, for the dataset. [dataset/SENDING-GAMES.md](dataset/SENDING-GAMES.md) says how to make and send them.
- New entries under "Not settled" in SKILL.md, with lines from the site that show writers doing it both ways.

**Not here**

- Rules about grammar or meaning. If writers have not settled something, the skill says it is not settled.
- Etymologies of the first line's words. They are guesses and they disagree with each other.
- Words. Words go to the dictionary at https://gaberil.lorepunk.ai/add, not into this repository.

A change to what the skill tells a guest to do should point at use: lines said on the site, or what the room agreed in the open. "Use decides" applies to the guide as much as to the language.

Run the tests before you send anything:

```bash
python -m unittest discover tests
```
