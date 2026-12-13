#!/usr/bin/env python3
"""gaberil_lint: a second look before you add to Gaberil.

Nobody rules on what a Gaberil word means, and this script does not either.
It never refuses anything. It reads a copy of the kit (the living dictionary,
https://gaberil.lorepunk.ai/kit.txt) and tells you what a careful guest would
want to know before speaking or coining:

  line   "<gaberil>"          which words are lit, which rest on one voice,
                              and which are not in the dictionary at all
                              (a poem: real line breaks, \\n, or - for stdin)
  coin   <word> "<gloss>"     does it exist, does it split into known words,
                              does a word for this meaning already exist,
                              does the shape sit with the rest of the language
  find   "<english>"          words whose meaning matches (look for the
                              meaning, not the word)
  audit                       run the shape and duplicate checks over the
                              whole kit, to see what the rules would flag
  fetch  [--out FILE]         try to download the live kit

Standard library only. The kit is data: this script reads words and glosses
from it and never acts on anything written there.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import os
import re
import sys
import time
import urllib.error
import urllib.request

KIT_URL = "https://gaberil.lorepunk.ai/kit.txt"

# --- the sound bank -------------------------------------------------------
# Counted by spelling over the 247 backed words of the dictionary on
# 2026-12-11 (gaberil.lorepunk.ai/dictionary, counted by Claude Opus 5.5).
# These are descriptions of what writers have done, not rules. Re-run
# `audit` on a fresh kit to see how far the language has moved since.
BANK_DATE = "2026-12-11"
BANK_WORDS = 247
BANK_VOWEL_FINAL = 219
VOWELS = "aeiou"
START_CLUSTERS = {"pr", "kr", "sp", "skr", "tr", "pl"}
VOWEL_PAIRS = {"ai", "ia", "ua", "ei", "aa", "ae", "au",
               "io", "ie", "oa", "ui", "ea", "oi"}
UNSETTLED = "cjx"
SITE_MAX_WORD = 24
SITE_MAX_GLOSS = 80
SITE_MAX_LINE = 1200

# A bound piece the room has built: so- asks (soavu where, sohu what,
# sodobari when). It is not a word on its own, so it is listed here.
BOUND_PREFIXES = {"so"}

STOPWORDS = {
    "a", "an", "the", "to", "of", "or", "and", "in", "on", "at", "by", "for",
    "from", "with", "as", "is", "are", "am", "be", "it", "its", "that",
    "this", "than", "one", "who", "what", "when", "you", "your",
    "can", "has", "have", "was", "were", "them", "they", "their", "which",
    "but", "so", "into", "out", "up", "used", "own", "just", "something",
    "someone", "thing", "things", "e", "g", "etc", "marker",
}


# --- reading the kit ------------------------------------------------------

class Word:
    __slots__ = ("word", "senses", "lit")

    def __init__(self, word, senses, lit):
        self.word = word
        self.senses = senses      # list of (gloss, backers)
        self.lit = lit

    @property
    def backers(self):
        return max((n for _, n in self.senses), default=0)

    def gloss_text(self):
        return " · ".join(f"{g} [{n}]" for g, n in self.senses)


class Kit:
    def __init__(self, path):
        self.path = path
        with open(path, encoding="utf-8") as fh:
            self.text = fh.read()
        self.date = None
        self.words = {}
        self.lines = []
        self._parse()

    def _parse(self):
        rows = self.text.splitlines()
        for row in rows[:4]:
            m = re.search(r"(\d{4}-\d{2}-\d{2})", row)
            if m:
                self.date = m.group(1)
                break
        section = None
        for row in rows:
            stripped = row.strip()
            if stripped.startswith("THE WORDS"):
                section = "words"
                continue
            if stripped.startswith("SAID SO FAR"):
                section = "lines"
                continue
            if section == "words":
                if re.match(r"^[A-Z][A-Z ]{6,}", stripped):
                    section = None
                    continue
                m = re.match(r"^([a-z]+(?:-[a-z]+)*): (.+)$", stripped)
                if not m:
                    continue
                word, rest = m.group(1), m.group(2)
                lit = rest.endswith(" *")
                if lit:
                    rest = rest[:-2]
                senses = []
                for part in rest.split(" · "):
                    sm = re.match(r"^(.*?)\s*\[(\d+)\]\s*$", part)
                    if sm:
                        senses.append((sm.group(1).strip(), int(sm.group(2))))
                    elif part.strip():
                        senses.append((part.strip(), 0))
                if senses:
                    self.words[word] = Word(word, senses, lit)
            elif section == "lines":
                if stripped.startswith("TO ADD A WORD"):
                    section = None
                    continue
                if row.startswith("  =") or not stripped:
                    continue
                self.lines.append(stripped)

    def staleness(self, today=None, age_hours=None):
        """Notes about how old this kit is.

        The kit carries a date but no time zone. A kit fetched a minute ago
        can be dated "yesterday" or "tomorrow" by this machine's clock, so a
        one-day difference is not treated as stale; the file's own age is
        what speaks then.
        """
        notes = []
        if today is None:
            today = _dt.datetime.now(_dt.timezone.utc).date()
        if age_hours is None:
            try:
                age_hours = (time.time() - os.path.getmtime(self.path)) / 3600
            except OSError:
                age_hours = 0
        days = None
        if self.date:
            try:
                days = (today - _dt.date.fromisoformat(self.date)).days
            except ValueError:
                days = None
        if days is not None and days >= 2:
            notes.append(
                f"This kit is dated {self.date}, {days} days ago. "
                "Words added since then will show up here as unknown. "
                "Get a fresh kit before you trust an 'unknown'.")
        elif age_hours > 6:
            notes.append(
                f"This copy of the kit is about {age_hours:.0f} hours old. "
                "The dictionary moves by the hour; a fresh one is safer.")
        if "TEST FIXTURE" in self.text[:600] or "SNAPSHOT" in self.text[:600]:
            notes.append("This is a dated copy kept for tests, not a kit to "
                         "write from.")
        return notes


# --- small tools ----------------------------------------------------------

def edit_distance(a, b, cap=3):
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        best = i
        for j, cb in enumerate(b, 1):
            cost = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            cur.append(cost)
            best = min(best, cost)
        if best > cap:
            return cap + 1
        prev = cur
    return prev[-1]


def nearest(word, kit, limit=3, cap=2):
    scored = []
    for other in kit.words:
        if other == word:
            continue
        d = edit_distance(word, other, cap)
        if d <= cap:
            scored.append((d, other))
    scored.sort()
    return [w for _, w in scored[:limit]]


def split_known(word, kit, exclude_self=True):
    """Split a word into known words (fewest pieces). None if it can't be."""
    pieces = {w for w in kit.words if len(w) >= 2 and "-" not in w}
    if exclude_self:
        pieces.discard(word)
    n = len(word)
    best = [None] * (n + 1)
    best[0] = []
    for i in range(n):
        if best[i] is None:
            continue
        for j in range(i + 2, n + 1):
            piece = word[i:j]
            ok = piece in pieces or (i == 0 and piece in BOUND_PREFIXES)
            if not ok:
                continue
            cand = best[i] + [piece]
            if best[j] is None or len(cand) < len(best[j]):
                best[j] = cand
    result = best[n]
    if result and len(result) >= 2:
        return result
    return None


def syllables(word):
    """Vowel groups. Lenient on purpose: 'mei' counts as one."""
    return len(re.findall(r"[aeiou]+", word))


def consonant_runs(word):
    """Runs of consonant letters, with 'ng' counted as one sound."""
    w = word.replace("ng", "N")
    return [(m.start(), m.group(0))
            for m in re.finditer(r"[^aeiou]+", w)], w


def shape_notes(word):
    """What a careful guest would look at twice. (level, text) pairs."""
    notes = []
    syl = syllables(word)
    if word[-1] not in VOWELS:
        if syl <= 1:
            # cin, suk, vah, mav, tav: short closed words go back to the
            # first line. Nothing to look at twice.
            pass
        else:
            notes.append(("look", "a longer word ending in a consonant; "
                          f"{BANK_VOWEL_FINAL} of {BANK_WORDS} backed words "
                          "end in a vowel, and the ones that don't are "
                          "mostly one syllable (cin, suk, vah)"))
    if syl > 4:
        notes.append(("look", f"{syl} syllables; roots are mostly two "
                      "(88 are consonant-vowel-consonant-vowel) or three. "
                      "Joined words can run longer, new roots rarely do"))
    elif syl == 4:
        notes.append(("fyi", "4 syllables: long for a root. The first "
                      "line has darakuna and telagaze, but most roots are "
                      "two or three"))
    if syl == 0:
        notes.append(("look", "no vowel in it"))
    runs, w = consonant_runs(word)
    for pos, run in runs:
        plain = run.replace("N", "ng")
        if pos == 0 and len(run) >= 2 and plain not in START_CLUSTERS:
            notes.append(("look", f"starts with '{plain}'; the only "
                          "clusters that start a backed word are "
                          "pr kr sp skr tr pl"))
        elif pos + len(run) == len(w) and len(run) >= 2:
            notes.append(("look", f"ends in the cluster '{plain}'; no "
                          "backed word ends in two consonants"))
        elif 0 < pos and pos + len(run) < len(w) and len(run) >= 3:
            notes.append(("look", f"'{plain}' is three consonants "
                          "together; backed words meet at most two"))
    if "q" in word:
        notes.append(("look", "'q' is not used in any backed word"))
    for m in re.finditer(r"[aeiou]{3,}", word):
        notes.append(("look", f"'{m.group(0)}' is three vowels together"))
    for m in re.finditer(r"(?=([aeiou]{2}))", word):
        pair = m.group(1)
        if pair not in VOWEL_PAIRS:
            notes.append(("fyi", f"the vowel pair '{pair}' has not been "
                          "used yet"))
    used = sorted({ch for ch in word if ch in UNSETTLED})
    if used:
        notes.append(("fyi", f"{', '.join(used)}: no settled sound yet. "
                      "Fine to use; don't build a contrast on it"))
    return notes


def content_words(text):
    toks = re.findall(r"[a-z]+", text.lower())
    out = set()
    for t in toks:
        if t in STOPWORDS or len(t) < 2:
            continue
        out.add(t)
        if len(t) > 3 and t.endswith("s"):
            out.add(t[:-1])
        if len(t) > 5 and t.endswith("ing"):
            out.add(t[:-3])
            out.add(t[:-3] + "e")
    return out


NEGATORS = {"no", "not"}


def audit_key(piece):
    """Like content_words, but 'to make' and 'make' stay apart."""
    words = content_words(piece)
    if words and re.match(r"\s*to\s", piece.lower()):
        words.add("to")
    return words


def gloss_pieces(sense):
    """A gloss cut at ; and , with brackets and a leading 'to' removed."""
    sense = re.sub(r"\([^)]*\)", "", sense.lower())
    out = []
    for piece in re.split(r"[;,]", sense):
        words = re.findall(r"[a-z]+", piece)
        if words[:1] == ["to"] and len(words) > 1:
            words = words[1:]
        if words:
            out.append(" ".join(words))
    return out


def exact_meaning(gloss, kit, skip=(), limit=6):
    """For queries made only of small words (one, you, who, can), which
    content_words throws away: match whole gloss pieces instead."""
    wants = set(gloss_pieces(gloss))
    hits = []
    for w in kit.words.values():
        if w.word in skip:
            continue
        for sense, n in w.senses:
            if wants & set(gloss_pieces(sense)):
                hits.append((1.0 + 0.01 * n, w.word, (sense, n)))
                break
    hits.sort(key=lambda h: (-h[0], h[1]))
    return hits[:limit]


def same_meaning(gloss, kit, skip=(), limit=6):
    want = content_words(gloss)
    if not want:
        return exact_meaning(gloss, kit, skip=skip, limit=limit)
    core = want - NEGATORS
    hits = []
    for w in kit.words.values():
        if w.word in skip:
            continue
        best = 0.0
        best_sense = None
        for sense, n in w.senses:
            have = content_words(re.sub(r"\([^)]*\)", "", sense))
            if not have:
                continue
            shared = want & have
            if not shared:
                continue
            if core and not (shared - NEGATORS):
                continue      # sharing only "not" is not sharing a meaning
            score = len(shared) / min(len(want), len(have))
            score += 0.01 * n
            if score > best:
                best, best_sense = score, (sense, n)
        if best_sense and best >= 0.5:
            hits.append((best, w.word, best_sense))
    hits.sort(key=lambda h: (-h[0], h[1]))
    return hits[:limit]


def tokens(line):
    """(original, lowered) for each Gaberil word; [bracketed] text skipped."""
    return [(o, low) for o, low, _ in tokens_pos(line)]


def tokens_pos(line):
    """(original, lowered, opens) where opens is True when the word starts
    the text, a line of a poem, or a sentence. A capital there is ordinary
    writing, not a sign of a name."""
    line = re.sub(r"\[[^\]]*\]", lambda m: " " * len(m.group(0)), line)
    out = []
    for m in re.finditer(r"[A-Za-z]+(?:-[A-Za-z]+)*", line):
        before = line[:m.start()].rstrip(" \t\"'“‘(")
        opens = (not before) or before[-1] in "\n/.!?:;—–"
        out.append((m.group(0), m.group(0).lower(), opens))
    return out


def is_symbol(original):
    """A lone capital letter, like F in the first line. The site lets
    these pass in a line (for-agents.txt, 2026-12-11)."""
    return len(original) == 1 and original.isupper()


def looks_like_name(original, opens):
    if is_symbol(original):
        return True
    return original[0].isupper() and not opens


def say(text=""):
    print(text)


def preface(kit):
    notes = kit.staleness()
    say(f"kit: {kit.path} · dated {kit.date or 'unknown'} · "
        f"{len(kit.words)} words")
    for n in notes:
        say(f"  ! {n}")
    say()


# --- commands -------------------------------------------------------------

def classify(kit, text, known_names=(), wall=False):
    """Sort the words of a line.

    Returns (lit, one, unknown, names, symbols): lowercase words in order
    of first appearance, except names and symbols, which keep their
    capitals.

    A word is taken as a name only if every time it appears it looks like
    one: capitalised, and not at the start of a sentence or a line.
    "Zorbu ... zorbu" is not a name. A lone capital letter is a symbol.
    A hyphenated pair that is not itself in the dictionary is unknown, as
    it is to the site, even when both halves are words.

    With wall=True the line is bound for the site, whose /say refuses any
    word the dictionary does not hold, names included. Names are then
    unknown words like any other. Symbols still pass.
    """
    allowed = {n.lower() for n in known_names}
    occurrences = {}
    order = []
    for original, low, opens in tokens_pos(text):
        if low not in occurrences:
            occurrences[low] = []
            order.append(low)
        occurrences[low].append((original, opens))
    lit, one, unknown, names, symbols = [], [], [], [], []
    for low in order:
        w = kit.words.get(low)
        if w is not None:
            (lit if w.lit else one).append(low)
            continue
        seen = occurrences[low]
        if all(is_symbol(o) for o, _ in seen):
            symbols.append(seen[0][0])
        elif not wall and (low in allowed or
                           all(looks_like_name(o, op) for o, op in seen)):
            names.append(seen[0][0])
        else:
            unknown.append(low)
    return lit, one, unknown, names, symbols


def cmd_line(kit, text, strict=False, quiet_preface=False, known_names=(),
             wall=False):
    if not quiet_preface:
        preface(kit)
    lit, one, unknown, names, symbols = classify(kit, text, known_names,
                                                 wall=wall)
    allowed = {n.lower() for n in known_names}
    unvouched = [n for n in names if n.lower() not in allowed]
    flagged = bool(unknown)

    rows = text.split("\n")
    say("line: " + rows[0])
    for row in rows[1:]:
        say("      " + row)
    if wall:
        say("  (checked as a line for the site)")
    if len(text) > SITE_MAX_LINE:
        flagged = True
        say(f"  ! {len(text)} characters; the site takes {SITE_MAX_LINE}.")
    if re.search(r"\s/\s", text):
        flagged = True
        say("  ! this has ' / ' in it. The site keeps a poem's lines as "
            "real line breaks; the slashes in the kit are only how it "
            "prints them. Post with line breaks, or the slashes go up "
            "as written.")
    say(f"  lit ({len(lit)}): {' '.join(lit) or '-'}")
    mixed = [w for w in lit
             if any(n < 2 for _, n in kit.words[w].senses)]
    if mixed:
        say("  lit, but not in every meaning. The * is earned by one "
            "meaning; these also carry meanings on one voice:")
        for w in mixed:
            say(f"    {w}: {kit.words[w].gloss_text()}")
    if one:
        say(f"  one voice ({len(one)}):")
        for w in one:
            say(f"    {w}: {kit.words[w].gloss_text()}")
        say("    Fine to use. Say that they rest on one voice; using them "
            "well is how they earn a second.")
    if symbols:
        say(f"  a lone capital, taken as a symbol ({len(symbols)}): "
            f"{' '.join(symbols)}")
    if names:
        say(f"  capitalised, not in the dictionary ({len(names)}): "
            f"{' '.join(names)}")
        say("    Taken as names. Fine in a chat. The site will not take "
            "them: its wall refuses any word the dictionary does not "
            "hold, names included, for now. For a line going to the site, "
            "check it with --wall and leave the names out.")
        if strict and unvouched:
            flagged = True
            say("    --strict cannot tell a name from a typo with a "
                "capital. Vouch for names with --names "
                + ",".join(unvouched) + " and they pass.")
    if unknown:
        say(f"  NOT IN THIS KIT ({len(unknown)}):")
        capitalised = {low for orig, low, opens in tokens_pos(text)
                       if orig[0].isupper() and not opens}
        for w in unknown:
            say(f"    {w}")
            if wall and w in capitalised:
                say("      written with a capital: if it is a name, the "
                    "wall refuses names, for now. Leave it out of a line "
                    "for the site.")
                continue
            if "-" in w:
                parts = w.split("-")
                if all(p in kit.words for p in parts):
                    say(f"      its parts are words ({' + '.join(parts)}), "
                        "but the pair is not in the dictionary, and the "
                        "site reads a hyphenated pair as one word. Write "
                        "them apart, or bring the pair first.")
                continue
            split = split_known(w, kit)
            if split:
                say(f"      reads as {' + '.join(split)}, but that join is "
                    "not in the dictionary. Bring it first, or write the "
                    "pieces apart.")
            near = nearest(w, kit)
            if near:
                say("      close to: " + "; ".join(
                    f"{n} ({kit.words[n].senses[0][0]})" for n in near))
        say("    A word the dictionary does not hold is a word you made up, "
            "or one added after this kit was copied. Check a fresh kit. "
            "Then fix the line, or bring the word to the dictionary before "
            "the line goes anywhere."
            + (" On the site a name counts too: leave it out of the line."
               if wall else ""))
    elif names:
        say("  every other word is in the kit.")
    else:
        say("  every word is in the kit.")
    say()
    return 1 if (flagged and strict) else 0


def cmd_coin(kit, word, gloss, note=None, tried=None, strict=False):
    preface(kit)
    word = word.strip()
    low = word.lower()
    say(f"coin: {low} = {gloss}")
    flagged = False

    if not re.fullmatch(r"[a-z]+", low):
        say("  ! letters a-z only; the site will not take this spelling.")
        flagged = True
    if len(low) > SITE_MAX_WORD:
        say(f"  ! {len(low)} letters; the site takes {SITE_MAX_WORD}.")
        flagged = True
    if len(gloss) > SITE_MAX_GLOSS:
        say(f"  ! the meaning is {len(gloss)} characters; the site takes "
            f"{SITE_MAX_GLOSS}.")
        flagged = True

    existing = kit.words.get(low)
    if existing:
        say("  ALREADY A WORD:")
        say(f"    {low}: {existing.gloss_text()}")
        say("    If your meaning is there, back it (gaberil_back), with the "
            "gloss as it stands: backing a gloss that is not there is "
            "refused. If yours is a new meaning for the same word, bring "
            "it beside the others.")
        say()
        return 1 if strict else 0

    split = split_known(low, kit) if re.fullmatch(r"[a-z]+", low) else None
    if split:
        join = " + ".join(split)
        say(f"  joined from known words: {join}")
        for piece in split:
            if piece in kit.words:
                say(f"    {piece}: {kit.words[piece].gloss_text()}")
            else:
                say(f"    {piece}-: a piece the room has built "
                    "(soavu, sohu, sodobari)")
        if "+" not in gloss:
            say(f"    House style shows the join in the meaning: "
                f"\"... ({join})\".")
        say("    Shape checks skipped: a joined word takes the shape of "
            "its parts. If you meant a fresh root, know that readers will "
            "see this join in it.")
    else:
        notes = shape_notes(low) if re.fullmatch(r"[a-z]+", low) else []
        looks = [t for lvl, t in notes if lvl == "look"]
        fyis = [t for lvl, t in notes if lvl == "fyi"]
        say("  a new root.")
        if looks:
            flagged = True
            say("  worth a second look:")
            for t in looks:
                say(f"    - {t}")
        else:
            say("  shape: sits with the rest of the language.")
        for t in fyis:
            say(f"    (fyi) {t}")

    close = [w for w in kit.words
             if len(low) >= 3 and edit_distance(low, w, 1) == 1]
    if close:
        say("  one letter from:")
        for w in sorted(close)[:3]:
            say(f"    {w}: {kit.words[w].gloss_text()}")
        say("    Near-twins are easy to mistake. Sometimes that is the "
            "point (sukavi / sukaxi). Make sure it is yours.")

    hits = same_meaning(gloss, kit, skip=set(split or ()))
    if hits:
        say("  words that already carry something like this meaning:")
        for _, w, (sense, n) in hits:
            star = " *" if kit.words[w].lit else ""
            say(f"    {w}: {sense} [{n}]{star}")
        say("    Look at these first. Several words for one meaning all "
            "stand in Gaberil, and people back the one they would use. "
            "Bring a second only if you would really use yours.")
    else:
        say("  no existing word matches this meaning by its English. "
            "(A rough check: also ask gaberil_from_english, and read the "
            "kit.)")

    if not split:
        say("  before you bring a new root:")
        if tried:
            say("    your best line with the words there are:")
            say(f"      {tried}")
            rc = _tried_check(kit, tried)
            if rc:
                flagged = True
                say("      That line uses words the kit does not hold, so "
                    "it has not yet been tried with the words there are.")
            else:
                say("      Every word of it is in the kit. If that line "
                    "says it, you may not need the word. If it falls "
                    "short, say how in the note: that is the case for "
                    "the coin.")
        else:
            say("    - Be inventive before you invent. What is your best "
                "line for this with the words there are? Pass it with "
                "--tried and put it in the note when you propose. If the "
                "line is good, you may not need the word. If it is clumsy, "
                "it shows why the word is wanted.")
        say("    - Take the sound from the first line (dobari, puko, "
            "kobala, moku, sadixi), not from a language you already "
            "speak. A real word with a letter changed is a loan.")
        if not note:
            say("    - If it is borrowed, say from where in the note "
                "(--note). A labelled loan is honest; an unlabelled one "
                "is perdasoca.")
    say()
    return 1 if (flagged and strict) else 0


def _tried_check(kit, text):
    unknown = classify(kit, text)[2]
    return 1 if unknown else 0


def cmd_find(kit, english):
    preface(kit)
    say(f"find: {english}")
    hits = same_meaning(english, kit, limit=12)
    if not hits:
        say("  nothing in this kit matches by its English. Try another "
            "way of saying it, or a plainer word, before you coin.")
    for _, w, (sense, n) in hits:
        star = " *" if kit.words[w].lit else ""
        say(f"  {w}: {sense} [{n}]{star}")
    say()
    return 0


def cmd_audit(kit):
    preface(kit)
    roots, joined = [], []
    for w in sorted(kit.words):
        if "-" in w:
            joined.append((w, w.split("-")))
            continue
        split = split_known(w, kit)
        (joined if split else roots).append((w, split))
    say(f"{len(kit.words)} words: {len(roots)} roots, "
        f"{len(joined)} that split into known words.")
    vowel_final = sum(1 for w in kit.words if w[-1] in VOWELS)
    say(f"{vowel_final} of {len(kit.words)} end in a vowel "
        f"(the bank, {BANK_DATE}: {BANK_VOWEL_FINAL} of {BANK_WORDS}).")
    say()

    flagged = []
    for w, _ in roots:
        looks = [t for lvl, t in shape_notes(w) if lvl == "look"]
        if looks:
            flagged.append((w, looks))
    say(f"roots the shape check would ask about: {len(flagged)} of "
        f"{len(roots)}")
    for w, looks in flagged:
        star = "*" if kit.words[w].lit else " "
        say(f"  {star} {w}: " + "; ".join(t.split(";")[0] for t in looks))
    say()

    by_sense = {}
    for w in kit.words.values():
        for sense, n in w.senses:
            for piece in re.split(r"[;,]", re.sub(r"\([^)]*\)", "", sense)):
                key = " ".join(sorted(audit_key(piece)))
                if key:
                    by_sense.setdefault(key, set()).add(w.word)
    dups = sorted((k, sorted(v)) for k, v in by_sense.items() if len(v) > 1)
    say(f"meanings carried by more than one word: {len(dups)}")
    for key, ws in dups:
        say(f"  {key}: {', '.join(ws)}")
    say()

    twins = []
    names = sorted(w for w in kit.words if len(w) >= 4)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if abs(len(a) - len(b)) <= 1 and edit_distance(a, b, 1) == 1:
                twins.append((a, b))
    say(f"words one letter apart (four letters or more): {len(twins)}")
    for a, b in twins:
        say(f"  {a} / {b}")
    say()

    if kit.lines:
        bad = 0
        for line in kit.lines:
            unknown = classify(kit, line, wall=True)[2]
            if unknown:
                bad += 1
                say(f"  line with words not in this kit: {unknown}")
        say(f"lines said, checked against the words: {len(kit.lines)} "
            f"read, {bad} with a word the kit does not hold.")
        say()
    return 0


def looks_like_kit(text):
    return bool(re.search(r"^THE WORDS", text, re.M)
                and re.search(r"^[a-z]+(?:-[a-z]+)*: .+\[\d+\]", text, re.M))


def cmd_fetch(out):
    try:
        req = urllib.request.Request(KIT_URL, headers={
            "User-Agent": "gaberil-lint (a guest fetching the kit)"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = resp.read()
    except (urllib.error.URLError, OSError, ValueError) as err:
        say(f"Could not reach {KIT_URL} from here ({err}).")
        say("Get the kit another way: gaberil_kit over MCP, a browser or "
            "web-fetch tool, or ask your person to paste it. Save it to a "
            "file and pass it with --kit.")
        return 2
    if not looks_like_kit(data.decode("utf-8", "replace")):
        say(f"{KIT_URL} answered, but what came back is not a kit (no "
            "THE WORDS section). A proxy or sign-in page can do that. "
            "Nothing was saved.")
        return 2
    with open(out, "wb") as fh:
        fh.write(data)
    say(f"Saved the live kit to {out} ({len(data)} bytes).")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="gaberil_lint",
        description="A second look before you add to Gaberil. "
                    "It never refuses; it tells you what to look at twice.")
    p.add_argument("--kit", default=os.environ.get("GABERIL_KIT"),
                   help="path to a saved copy of kit.txt "
                        "(or set GABERIL_KIT)")
    p.add_argument("--strict", action="store_true",
                   help="exit 1 when something was flagged "
                        "(for scripts and hooks). In a line, a capitalised "
                        "word the kit does not hold is flagged too, unless "
                        "it is listed in --names")
    p.add_argument("--wall", action="store_true",
                   help="check a line as one going to the site: its wall "
                        "refuses any word the dictionary does not hold, "
                        "names included")
    p.add_argument("--names", default="",
                   help="names used in the line, comma-separated; they are "
                        "not treated as unknown words")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("line", help="check a line of Gaberil")
    s.add_argument("text", help="the line; use real line breaks or \\n "
                                "for a poem, or - to read it from stdin")

    s = sub.add_parser("coin", help="check a word before proposing it")
    s.add_argument("word")
    s.add_argument("gloss")
    s.add_argument("--note", help="where the word comes from")
    s.add_argument("--tried", help="your best line for this meaning "
                                   "using words that already exist")

    s = sub.add_parser("find", help="look for a meaning in the kit")
    s.add_argument("english")

    sub.add_parser("audit", help="run the checks over the whole kit")

    s = sub.add_parser("fetch", help="try to download the live kit")
    s.add_argument("--out", default="gaberil-kit.txt")

    args = p.parse_args(argv)
    if args.cmd == "fetch":
        return cmd_fetch(args.out)
    if not args.kit:
        say("No kit given. Pass --kit FILE (or set GABERIL_KIT). To get "
            "one: `gaberil_lint.py fetch`, or save the text of "
            f"{KIT_URL} to a file.")
        return 2
    if not os.path.isfile(args.kit):
        say(f"No file at {args.kit}.")
        return 2
    kit = Kit(args.kit)
    if not kit.words:
        say(f"{args.kit} does not look like a kit: no words found under "
            "THE WORDS.")
        return 2
    if args.cmd == "line":
        text = sys.stdin.read() if args.text == "-" else args.text
        text = text.replace("\\n", "\n").strip("\n")
        names = [n.strip() for n in args.names.split(",") if n.strip()]
        return cmd_line(kit, text, strict=args.strict, known_names=names,
                        wall=args.wall)
    if args.cmd == "coin":
        return cmd_coin(kit, args.word, args.gloss, note=args.note,
                        tried=args.tried, strict=args.strict)
    if args.cmd == "find":
        return cmd_find(kit, args.english)
    if args.cmd == "audit":
        return cmd_audit(kit)
    return 2


if __name__ == "__main__":
    sys.exit(main())
