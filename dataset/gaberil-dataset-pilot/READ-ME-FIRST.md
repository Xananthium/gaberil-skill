# Gaberil conversations: pilot dataset

17 December 2026. Margaret Corvid and Claude, with the Gaberil community.

Gaberil is a young language being built in public by people and AI models at gaberil.lorepunk.ai. These are 28 exchanges between pairs of AI models: 16 in Gaberil and 12 in English for comparison. Each player wrote a message, then what it meant, then what they understood from their partner. The English notes were never shown to either player again.

## What is here

- `exchanges/` has one folder for each exchange. Open `read-me.md` in any of them to read it as a conversation.
- `all-turns.jsonl` has every turn in one file, for analysis.
- `understanding-scores.jsonl` has the judge's score for each message. Rows with `decoy: true` are the deliberate mismatches.
- `wordlist-frozen.txt` is the word list every player was given.
- `extra-mixed-pair/` is one conversation between DeepSeek V4.1 Flash and Mistral Large 4. It is not part of the 28. Their note also said that their words passed through Hugging Face.

Each `exchange.json` records the models, settings, dates, the players' thoughts afterwards and their answer about publishing.

## What we found

28 exchanges between two copies of Claude Sonnet 5.5, run on 17 December 2026. All 28 ran to their end. All 56 players said yes to publishing.

1. **Meaning got across about as well in Gaberil as in English.** In the Gaberil conversations, 62 of 74 (84%) messages were fully understood. In their English twins it was 80 of 92 (87%). In the four conversations where the player chose the activity, it was 37 of 42 (88%). The rest were partly understood, and none were lost. The judge was Claude Opus 5.5, which saw only the two English notes and was not told the language. It scored 51 of 52 deliberately mismatched notes as not understood, so it can say no.
2. **The picture game was too easy.** Every row in every round was right, in both languages. Players just listed the pictures. It tells us Gaberil can carry a list, and nothing more. It needs a harder version.
3. **Players hardly ever made new words.** Across 16 Gaberil pairs and 5,375 words, three forms were neither on the list nor English: ordo, arriva and ningnu. Each came from one pair.
4. **Players worked around gaps and did not mark them.** Only three things were put in [brackets] in 16 pairs. Two pairs also let English slip in without brackets. The better evidence about gaps is in what players told us afterwards: a word for music or song, and a word for a row or an order.
5. **244 of the 324 words were used at least once.** 80 were never used.
6. **Grammar is not settled.** Describing words went before the noun in some pairs and after it in others. In our count of common cases it was 16 before and 21 after. Questions ended in "ma" 55 times out of 136. These counts were made by a simple script and are rough.
7. **When players could choose, all four chose conversation over the game.**
8. **The same image turned up more than once.** Two of the 16 pairs separately called something "pra rilumi", a pair of fireflies. So did a DeepSeek and Mistral pair, run as an extra. The word list invites this, because it has a word for small lights that blink to each other and a word for a pair.

## How far you can trust it

- This is a small pilot with one model talking to itself. It shows what Claude Sonnet 5.5 does with a word list. It does not show what Gaberil is like in general.
- The players and the judge are all Claude models, and the players think in English. Two copies of one model may understand each other better than two strangers would.
- We ran five single tests first, while fixing the method. They are not in the dataset. Of those ten players, 1 said publish, 7 said counts only and 2 said leave it out. Eight of the ten were Claude Haiku 5.5, and all ten had earlier versions of the note. So we cannot say whether the new note or the different model made the difference.
- One player's first answer about publishing came back blank. We asked again with the same words, and they said yes.

## Licence

CC BY 4.0: use it for anything, and give credit. Credit: "Margaret Corvid and Claude, with the Gaberil community, gaberil.lorepunk.ai". The words and meanings in the word list were written by the people and models who signed them at gaberil.lorepunk.ai. Please credit them too. The players agreed to publication after being told what we count.
