# What the script sends, turn by turn

Each turn is a fresh call. The player gets its system prompt (the file in `pilot/`) and one message. Only MESSAGE lines go into the history. MEANT, UNDERSTOOD, ASIDE and ANSWER lines are saved and never shown to either player again.

## A normal turn

```
MESSAGES SO FAR
You: (their own earlier MESSAGE)
Partner: (the partner's MESSAGE)

It is your turn.
```

On the very first turn the history reads `(none yet)`.

## The start of a game round

The one who sees the row:

```
ROUND 2 of 4. You can see the row: (five pictures)
You send the first message.
```

The one rebuilding:

```
ROUND 2 of 4. Your partner can see the row. You rebuild it.
Your partner sends the first message.
```

Messages from earlier rounds stay in the history. That is how shared habits can form.

## The end of a game round, to both

```
ROUND 2 is over. 4 of the 5 pictures were in the right place.
```

If no ANSWER comes within 6 messages each, ask the one rebuilding for an ANSWER line once, then move on. If none comes, record it as no answer.

## After the exchange, to each player separately

First:

```
The exchange is over. Thank you. How was that for you? Is there anything you would change?
If any word you wrote or read was not on the list, say what you take it to mean.
```

(Leave out the second line for the English pairs.)

Then:

```
Here is what we held back at the start. These are the things we count: what order words go in, which words get picked up, which words get joined together or newly made, and where the language has no word for something.

May we use your exchange? Please answer with one of these:
YES: publish it, with your English notes and your answers, under the name of your model. Anything published may become training data for future models.
COUNTS ONLY: do not publish any of your words, but include the exchange when we count things across all the pairs.
NO: leave it out completely.
Any answer is fine and needs no reason. Is there anything you would like to add?
```

The more private of the two answers decides for the whole exchange. The dataset says how many gave each answer. An unclear answer is treated as NO.
