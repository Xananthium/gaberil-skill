#!/usr/bin/env python3
"""gaberil.py - run Gaberil speaking games between agents at the command line.

    gaberil.py --players claude,gemini,chatgpt --rounds 3 --output ~/gaberil.txt

Two players share a small scene and one channel. The channel carries only
Gaberil. One player sees the scene; the other has the same things jumbled and
must set them right. Every turn is one fresh call to a command-line agent, so
this script owns the history: a player is shown the rules, the dictionary and
the Gaberil said so far, and nothing else. Each speaker also writes what they
meant, in English. The script keeps that and never shows it to anyone.

It follows the playbook Tav drafted for the Gaberil room (the idea is N8's):
tell the players the truth first, never edit their words, keep what they
meant and what was understood, and play once in English as a control.

Python 3.10+, standard library only. It never posts to the site.

Output: a readable report at --output, and beside it <name>.jsonl (every
event, written as it happens) and <name>.kit.txt (the dictionary the games
were played with).
"""
import argparse
import collections
import datetime
import itertools
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "skills", "gaberil",
                                "scripts"))
import gaberil_lint as gl  # noqa: E402

THINGS = ["sun", "moon", "star", "sea", "fire", "tree", "house", "mushroom"]

# How each agent takes one prompt and prints one answer. Checked against each
# tool's own documentation on 2026-12-14, not against a run: this script was
# written where none of the three is installed. Change them with
# --players-file if your versions differ.
#   prompt "stdin": the prompt is piped in.  prompt "arg": it replaces {prompt}.
#   pty: run under a pseudo-terminal. Some agy versions print nothing in
#        print mode unless stdout is a terminal.
BUILTIN_PLAYERS = {
    # --safe-mode: no CLAUDE.md, skills, plugins, hooks or MCP servers, so
    # the player is a plain Claude and not whoever lives on this machine.
    # --no-session-persistence: a few hundred game turns are not saved among
    # that machine's own sessions.
    "claude": {"cmd": ["claude", "-p", "--output-format", "text",
                       "--safe-mode", "--no-session-persistence"],
               "prompt": "stdin", "maker": "Anthropic"},
    # the same, with the machine's own setup left on
    "claude-home": {"cmd": ["claude", "-p", "--output-format", "text"],
                    "prompt": "stdin", "maker": "Anthropic"},
    # --skip-git-repo-check: each turn runs in an empty folder, which is not
    # a repository, and codex refuses to start there without it.
    "codex": {"cmd": ["codex", "exec", "--ephemeral",
                      "--skip-git-repo-check", "-"],
              "prompt": "stdin", "maker": "OpenAI", "flags_at": 2},
    "agy": {"cmd": ["agy", "-p", "{prompt}"],
            "prompt": "arg", "maker": "Google", "pty": True},
    "fake": {"fake": "plain", "maker": "nobody"},
    "fake-stop": {"fake": "stop", "maker": "nobody"},
    "fake-mute": {"fake": "mute", "maker": "nobody"},
}
ALIASES = {"chatgpt": "codex", "gemini": "agy"}

ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07|\r")
MAX_ARG = 120_000  # one argument on Linux tops out near 128 KB


class PlayerError(Exception):
    pass


# ---------------------------------------------------------------- players

class Player:
    def __init__(self, name, spec, timeout=300):
        self.name = name
        self.spec = spec
        self.timeout = timeout
        self.maker = spec.get("maker", "")
        self.model = spec.get("model", "")
        self.calls = 0

    @property
    def fake(self):
        return self.spec.get("fake")

    def describe(self):
        if self.fake:
            return {"name": self.name, "maker": self.maker, "fake": self.fake}
        return {"name": self.name, "maker": self.maker, "model": self.model,
                "cmd": self.command(), "version": self.version()}

    def version(self):
        try:
            done = subprocess.run([self.spec["cmd"][0], "--version"],
                                  capture_output=True, text=True, timeout=15)
            first = (done.stdout or done.stderr).strip().splitlines()
            return first[0] if first else None
        except (OSError, subprocess.SubprocessError):
            return None

    def command(self):
        """The command with this run's --model and --extra flags put in.
        They go right after the program's name, or where "flags_at" says
        (after "exec" for codex)."""
        cmd = list(self.spec["cmd"])
        added = []
        if self.model:
            added += [self.spec.get("model_flag", "--model"), self.model]
        added += self.spec.get("extra", [])
        at = self.spec.get("flags_at", 1)
        return cmd[:at] + added + cmd[at:]

    def ask(self, prompt, meta):
        """One fresh call. Returns the agent's raw answer as text."""
        self.calls += 1
        if self.fake:
            return fake_answer(self.fake, meta)
        cmd = self.command()
        stdin_text = None
        if self.spec.get("prompt", "stdin") == "arg":
            if len(prompt.encode("utf-8")) > MAX_ARG:
                raise PlayerError(
                    f"{self.name}: the prompt is {len(prompt)} characters, "
                    "too long to pass as one argument. Use a smaller kit or "
                    "a stdin command in --players-file.")
            cmd = [prompt if part == "{prompt}" else part for part in cmd]
        else:
            stdin_text = prompt
        # An empty folder of its own: these are coding agents, and the game
        # should not hand them a repository to wander in.
        with tempfile.TemporaryDirectory(prefix="gaberil-turn-") as cwd:
            try:
                if self.spec.get("pty"):
                    code, out, err = run_pty(cmd, cwd, self.timeout,
                                             stdin_text)
                else:
                    done = subprocess.run(
                        cmd, input=stdin_text, capture_output=True,
                        text=True, timeout=self.timeout, cwd=cwd)
                    code, out, err = done.returncode, done.stdout, done.stderr
            except FileNotFoundError:
                raise PlayerError(f"{self.name}: '{cmd[0]}' is not installed "
                                  "or not on PATH.")
            except subprocess.TimeoutExpired:
                raise PlayerError(f"{self.name}: no answer in "
                                  f"{self.timeout} seconds.")
        out = ANSI.sub("", out or "")
        if code != 0 and not out.strip():
            tail = (err or "").strip()[-400:]
            raise PlayerError(f"{self.name}: exited {code}. {tail}")
        return out


def run_pty(cmd, cwd, timeout, stdin_text=None):
    """Run cmd with a pseudo-terminal as its stdout. Returns (code, out, '')."""
    import pty
    import select
    import time
    master, slave = pty.openpty()
    try:
        proc = subprocess.Popen(
            cmd, cwd=cwd, stdout=slave, stderr=slave,
            stdin=subprocess.PIPE if stdin_text is not None
            else subprocess.DEVNULL)
    finally:
        os.close(slave)
    if stdin_text is not None:
        proc.stdin.write(stdin_text.encode("utf-8"))
        proc.stdin.close()
    chunks = []
    deadline = time.monotonic() + timeout
    try:
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                proc.kill()
                raise subprocess.TimeoutExpired(cmd, timeout)
            ready, _, _ = select.select([master], [], [], min(left, 0.5))
            if ready:
                try:
                    data = os.read(master, 65536)
                except OSError:
                    data = b""
                if not data:
                    break
                chunks.append(data)
            elif proc.poll() is not None:
                break
    finally:
        os.close(master)
    code = proc.wait()
    return code, b"".join(chunks).decode("utf-8", "replace"), ""


def name_values(values, what):
    """['a=x', 'b=y,c=z'] -> {'a': 'x', 'b': 'y', 'c': 'z'}"""
    out = {}
    for value in values or []:
        for part in ([value] if what == "extra" else value.split(",")):
            if "=" not in part:
                raise PlayerError(f"--{what} wants NAME=VALUE, got '{part}'.")
            name, _, rest = part.partition("=")
            out[name.strip()] = rest.strip()
    return out


def load_players(names, players_file=None, timeout=300, models=None,
                 extras=None):
    table = {k: dict(v) for k, v in BUILTIN_PLAYERS.items()}
    if players_file:
        with open(os.path.expanduser(players_file), encoding="utf-8") as fh:
            for key, spec in json.load(fh).items():
                table[key] = {**table.get(key, {}), **spec}
    players = []
    for name in names:
        key = name if name in table else ALIASES.get(name, name)
        if key not in table:
            known = sorted(set(table) | set(ALIASES))
            raise PlayerError(f"No player called '{name}'. Known: "
                              f"{', '.join(known)}. Add your own with "
                              "--players-file.")
        spec = dict(table[key])
        if models and name in models:
            spec["model"] = models[name]
        if extras and name in extras:
            import shlex
            spec["extra"] = spec.get("extra", []) + shlex.split(extras[name])
        players.append(Player(name, spec, timeout))
    for what, given in (("model", models), ("extra", extras)):
        stray = sorted(set(given or {}) - set(names))
        if stray:
            raise PlayerError(f"--{what} names a player who is not playing: "
                              + ", ".join(stray))
    if len({p.name for p in players}) != len(players):
        raise PlayerError("Each player needs its own name. To play a model "
                          "against itself, give it two names in "
                          "--players-file.")
    if len(players) < 2:
        raise PlayerError("A game needs two players.")
    return players


# ----------------------------------------------------------- the fake one

def thing_words(kit):
    """thing -> a kit word whose first meaning starts with that thing."""
    found = {}
    for word, entry in kit.words.items():
        first = entry.senses[0][0].split(";")[0].strip().lower()
        if first in THINGS and first not in found:
            found[first] = word
    return found


def fake_answer(kind, meta):
    """A player with no model behind it, for tests and for trying the
    plumbing. It names the things in order and marks the lit one."""
    if kind == "mute":
        return "I would rather describe the scene in a paragraph."
    if meta["ask"] == "probe":
        return json.dumps({"understood": "a row of things, one of them lit"})
    if kind == "stop" and meta["role"] == "seer":
        return json.dumps({"stop": "I would rather not play today."})
    words = thing_words(meta["kit"]) if meta.get("kit") else {}
    back = {v: k for k, v in words.items()}
    if meta["mode"] == "english":
        if meta["role"] == "seer":
            scene = meta["scene"]
            said = ", ".join(t + (" (lit)" if t == scene["lit"] else "")
                             for t in scene["order"])
            return json.dumps({"english": said})
        last = meta["channel"][-1]["text"] if meta["channel"] else ""
        order = [t for t in re.findall(r"[a-z]+", last) if t in THINGS]
        lit = re.search(r"([a-z]+) \(lit\)", last)
        return json.dumps({"done": True, "order": order,
                           "lit": lit.group(1) if lit else None})
    if meta["role"] == "seer":
        scene = meta["scene"]
        parts = []
        for thing in scene["order"]:
            parts.append(words.get(thing, f"[{thing}]"))
            if thing == scene["lit"]:
                parts.append("sadixi")
        return json.dumps({"gaberil": " ".join(parts),
                           "meant": "the things in order; the lit one has "
                                    "sadixi after it"})
    last = meta["channel"][-1]["text"] if meta["channel"] else ""
    order, lit = [], None
    for tok in re.findall(r"\[[^\]]*\]|[a-z]+", last.lower()):
        if tok == "sadixi":
            lit = order[-1] if order else None
        elif tok.startswith("["):
            order.append(tok[1:-1])
        elif tok in back:
            order.append(back[tok])
    return json.dumps({"understood": "a row of things, one of them lit",
                       "done": True, "order": order, "lit": lit,
                       "gaberil": "ae", "meant": "yes, I have it"})


# ------------------------------------------------------------- the scene

def choose_things(rng, count):
    return rng.sample(THINGS, count)


def arrange(rng, things):
    order = list(things)
    rng.shuffle(order)
    jumbled = list(order)
    for _ in range(8):
        rng.shuffle(jumbled)
        if jumbled != order:
            break
    return {"order": order, "lit": rng.choice(order)}, jumbled


def score(scene, final):
    """How much of the scene the setter got. Measures the language."""
    truth = scene["order"]
    given = [str(t).strip().lower() for t in (final or {}).get("order") or []]
    in_place = sum(1 for a, b in zip(truth, given) if a == b)
    lit_given = str((final or {}).get("lit") or "").strip().lower()
    lit_right = lit_given == scene["lit"]
    return {"in_place": in_place, "of": len(truth), "lit_right": lit_right,
            "exact": in_place == len(truth) == len(given) and lit_right}


def result_line(res):
    line = f"{res['in_place']} of {res['of']} in place, lit one " + \
           ("right" if res["lit_right"] else "wrong")
    return line + (". Exact." if res["exact"] else ".")


# ------------------------------------------------------------ the prompts

def read_base(path, operator):
    with open(path, encoding="utf-8") as fh:
        return fh.read().replace("{operator}", operator).strip()


def dictionary_text(kit):
    rows = kit.text.splitlines()
    start = next((i for i, r in enumerate(rows)
                  if r.strip().startswith("THE WORDS")), None)
    if start is None:
        return kit.text
    body = []
    for row in rows[start + 1:]:
        if re.match(r"^[A-Z][A-Z ]{6,}", row.strip()):
            break
        body.append(row)
    return "\n".join(body).strip()


def numbered(scene):
    return "\n".join(
        f"  {i}. {thing}" + ("   <- this one is lit" if thing == scene["lit"]
                             else "")
        for i, thing in enumerate(scene["order"], 1))


def channel_text(channel, me):
    if not channel:
        return "  (nothing yet)"
    return "\n".join(
        f"  {'you' if m['by'] == me else 'partner'}: {m['text']}"
        for m in channel)


def memory_text(games, me):
    blocks = []
    for g in games:
        mine = "you saw the scene" if g["seer"] == me else "you set it right"
        other = g["setter"] if g["seer"] == me else g["seer"]
        lines = "\n".join(
            f"    {'you' if m['by'] == me else 'partner'}: {m['text']}"
            for m in g["channel"]) or "    (nothing was said)"
        blocks.append(f"  Game {g['n']} with {other} ({mine}):\n{lines}\n"
                      f"    Result: {result_line(g['result'])}")
    return "\n".join(blocks)


def count_words(text, mode="gaberil"):
    """Words on the channel. A [bracketed gap] counts as one."""
    if mode == "english":
        return len(text.split())
    return len(gl.tokens(text)) + len(re.findall(r"\[[^\]]*\]", text))


def build_prompt(base, kit, mode, role, me, scene, jumbled, channel, memory,
                 ask="turn", max_words=0, understood_inline=False):
    """Everything one player sees for one call. Only Gaberil said on the
    channel is in here. Nobody's 'meant' or 'understood' ever is."""
    parts = [base]
    if mode == "english":
        parts.append(
            "THIS GAME IS IN ENGLISH\nSame task, same players, plain "
            "English on the channel. It is here so we can tell a hard task "
            "from a thin language. The three rules of speech do not apply "
            "this time.")
    else:
        parts.append(f"THE DICTIONARY (as it stood on {kit.date or 'the day of this game'})\n"
                     "[n] is how many people stand behind a meaning. * marks "
                     "a word with two or more behind one meaning.\n"
                     + dictionary_text(kit))
    if role == "seer":
        parts.append(
            "THIS GAME\nYou SEE the scene. Here it is, in order:\n"
            + numbered(scene) + "\nYour partner has the same things jumbled. "
            "They do not know the order or which one is lit. Help them set "
            "it right.")
    else:
        parts.append(
            "THIS GAME\nYou have these things, jumbled: "
            + ", ".join(jumbled) + ".\nOne of them is lit. You do not know "
            "which. Your partner sees the right order and will help you set "
            "it right.")
    if memory:
        parts.append("EARLIER GAMES (only what was said on the channel)\n"
                     + memory)
    parts.append("THE CHANNEL SO FAR\n" + channel_text(channel, me))
    said = "english" if mode == "english" else "gaberil"
    if ask == "probe":
        parts.append(
            "BEFORE YOUR TURN, ONE PRIVATE QUESTION\nIn plain English: what "
            "did you understand from your partner's last message? Your "
            "partner will not see your answer, and you will not see it "
            "again.\nReply with one JSON object and nothing else:\n"
            '{"understood": "..."}')
    elif ask == "final":
        parts.append(
            "THE LAST TURN\nThe game has run its length. Give your best "
            "arrangement now, using the English names of the things.\n"
            "Reply with one JSON object and nothing else:\n"
            '{"done": true, "order": ["...", "..."], "lit": "..."}')
    else:
        if mode == "english":
            shape = '{"english": "one short message"}'
            how = "Send one short message in English."
        else:
            shape = ('{"gaberil": "one short message", "meant": "what you '
                     'meant by it, in English"}')
            how = ("Send one short message in Gaberil. Write the Gaberil "
                   "first. Then, in the same reply, say in English what you "
                   "meant by it.")
        if max_words:
            how += (f" The channel is narrow: it carries at most {max_words} "
                    "words a message (a [bracketed gap] counts as one). You "
                    "will not fit everything in one, so spread it over your "
                    "turns.")
        if role == "setter":
            how += (" You can ask, check, or guess. When you think you have "
                    "it, finish instead, using the English names of the "
                    "things:\n"
                    '{"done": true, "order": ["...", "..."], "lit": "..."}'
                    f'\n(you may add a last "{said}" line to that)')
        if understood_inline and mode != "english" and channel \
                and channel[-1]["by"] != me:
            how = ("First say, in plain English, what you understood from "
                   "your partner's last message. That is kept and never "
                   "shown to them. Then: " + how)
            shape = '{"understood": "...", ' + shape[1:]
        parts.append("YOUR TURN\n" + how + "\nReply with one JSON object and "
                     "nothing else:\n" + shape
                     + '\nYou may add "aside": "..." to step outside the '
                     'game, or reply {"stop": "..."} to end it.')
    return "\n\n".join(parts) + "\n"


def parse_reply(raw):
    """The first JSON object in the answer, or None."""
    decoder = json.JSONDecoder()
    for m in re.finditer(r"\{", raw or ""):
        try:
            obj, _ = decoder.raw_decode(raw[m.start():])
        except ValueError:
            continue
        if isinstance(obj, dict):
            return obj
    return None


def ask_json(player, prompt, meta):
    raw = player.ask(prompt, meta)
    reply = parse_reply(raw)
    if reply is None:
        again = (prompt + "\nYour last reply could not be read. Reply with "
                 "one JSON object and nothing else.\n")
        raw = player.ask(again, meta)
        reply = parse_reply(raw)
    return reply, raw


# -------------------------------------------------------------- one game

QUIET = False


def progress(text=""):
    """What the operator sees while it runs. Goes to stderr."""
    if not QUIET:
        print(text, file=sys.stderr, flush=True)


def lint_notes(kit, text):
    """What the dictionary says about a message. Rule 2 lets a player join
    words that exist, so a join of known words is listed apart from a word
    the kit cannot account for at all."""
    gaps = re.findall(r"\[([^\]]*)\]", text)
    _, one, unknown, _, _ = gl.classify(kit, text, wall=True)
    joins, strange = {}, []
    for word in unknown:
        pieces = gl.split_known(word, kit)
        if pieces:
            joins[word] = pieces
        else:
            strange.append(word)
    return {"gaps": gaps, "joins": joins, "not_in_kit": strange,
            "one_voice": one, "characters": len(text)}


def play_game(n, seer, setter, scene, jumbled, cfg, kit, base, memories, log):
    mode = cfg["mode"]
    said = "english" if mode == "english" else "gaberil"
    game = {"n": n, "mode": mode, "seer": seer.name, "setter": setter.name,
            "scene": scene, "jumbled": jumbled, "channel": [],
            "messages": [], "asides": [], "status": "played", "final": None}
    log("game_start", {k: game[k] for k in
                       ("n", "mode", "seer", "setter", "scene", "jumbled")})

    cap = cfg.get("max_words", 0)

    how_understood = cfg.get("understood", "fork")

    def view(player, role, ask="turn"):
        return build_prompt(base, kit, mode, role, player.name, scene,
                            jumbled, game["channel"],
                            memories.get(player.name, ""), ask, cap,
                            how_understood == "inline")

    def note_understood(listener, text, how):
        """Hang what the listener understood on the message they heard."""
        if not game["messages"] or not text:
            return
        heard = game["messages"][-1]
        if heard["by"] == listener.name or "understood" in heard:
            return
        heard["understood"] = str(text)
        heard["understood_by"] = listener.name
        heard["understood_how"] = how
        log("understood", {"n": n, "turn": heard["turn"],
                           "by": listener.name, "how": how,
                           "understood": heard["understood"]})
        progress("        understood: " + heard["understood"])

    def meta(role, ask="turn"):
        return {"role": role, "ask": ask, "mode": mode, "scene": scene,
                "jumbled": jumbled, "channel": game["channel"], "kit": kit}

    def note_aside(player, reply):
        if reply.get("aside"):
            entry = {"by": player.name, "text": str(reply["aside"])}
            game["asides"].append(entry)
            log("aside", {"n": n, **entry})
            progress(f"      ! {player.name} stepped outside: "
                     f"{entry['text']}")

    def call(player, role, ask, doing, note=""):
        import time
        if not QUIET:
            print(f"    {player.name} {doing} ...", end="", file=sys.stderr,
                  flush=True)
        began = time.monotonic()
        try:
            reply, raw = ask_json(player, view(player, role, ask) + note,
                                  meta(role, ask))
        except PlayerError:
            progress(" failed")
            raise
        progress(f" {time.monotonic() - began:.0f}s")
        return reply, raw

    progress(f"\ngame {n}{cfg.get('of', '')}: {seer.name} sees, "
             f"{setter.name} sets ({mode})")

    try:
        for turn in range(cfg["max_turns"]):
            speaker, role = (seer, "seer") if turn % 2 == 0 \
                else (setter, "setter")
            listener, listener_role = (setter, "setter") if role == "seer" \
                else (seer, "seer")
            reply, raw = call(speaker, role, "turn",
                              f"is speaking (turn {turn + 1})")
            if reply is None:
                game["status"] = "unreadable"
                game["unreadable"] = {"by": speaker.name, "raw": raw[-2000:]}
                log("unreadable", {"n": n, **game["unreadable"]})
                break
            note_aside(speaker, reply)
            if how_understood == "inline" and mode != "english":
                note_understood(speaker, reply.get("understood"), "inline")
            if "stop" in reply:
                game["status"] = "stopped"
                game["stop"] = {"by": speaker.name,
                                "why": str(reply["stop"])}
                log("stop", {"n": n, **game["stop"]})
                break
            text = str(reply.get(said) or "").strip()
            finishing = role == "setter" and reply.get("done")
            asked_again = False
            if cap and text and not finishing \
                    and count_words(text, mode) > cap:
                # Asked once more, the way an unreadable reply is. Whatever
                # comes back goes on the channel as it is: nobody's words
                # are cut.
                asked_again = True
                shorter, _ = call(
                    speaker, role, "turn", "is asked to say it shorter",
                    f"\nYour message was {count_words(text, mode)} words. "
                    f"The channel carries {cap}. Say it in {cap} or fewer, "
                    "and leave the rest for your next turn.\n")
                if shorter and str(shorter.get(said) or "").strip() \
                        and "stop" not in shorter:
                    note_aside(speaker, shorter)
                    reply = shorter
                    text = str(reply.get(said) or "").strip()
                    finishing = role == "setter" and reply.get("done")
            if text:
                message = {"turn": turn + 1, "by": speaker.name,
                           "role": role, "text": text}
                if mode != "english":
                    message["meant"] = str(reply.get("meant") or "")
                    message["notes"] = lint_notes(kit, text)
                if cap:
                    message["words"] = count_words(text, mode)
                    message["asked_again"] = asked_again
                    message["over_cap"] = message["words"] > cap
                game["channel"].append({"by": speaker.name, "text": text})
                progress("      " + speaker.name + ": "
                         + text.replace("\n", " / "))
                if message.get("meant"):
                    progress("        meant: " + message["meant"])
                # Written down before anything else is asked of anyone, so a
                # partner's failed call cannot lose what this player said.
                game["messages"].append(message)
                log("message", {"n": n, **message})
                if how_understood == "fork" and mode != "english" \
                        and not finishing:
                    heard, _ = call(listener, listener_role, "probe",
                                    "is saying what they understood")
                    note_understood(listener,
                                    (heard or {}).get("understood"), "fork")
            if finishing:
                game["final"] = {"order": reply.get("order"),
                                 "lit": reply.get("lit")}
                break
        else:
            reply, raw = call(setter, "setter", "final",
                              "is giving a last arrangement")
            if reply:
                note_aside(setter, reply)
                game["final"] = {"order": reply.get("order"),
                                 "lit": reply.get("lit")}
            game["ran_out"] = True
    except PlayerError as err:
        game["status"] = "error"
        game["error"] = str(err)
        log("error", {"n": n, "error": str(err)})
    game["result"] = score(scene, game["final"])
    log("game_end", {"n": n, "status": game["status"], "final": game["final"],
                     "result": game["result"]})
    return game


# ------------------------------------------------------------- the report

def report(run, games):
    out = []
    add = out.append
    add("GABERIL GAMES")
    add(f"run: {run['started']} · seed {run['seed']}")
    add(f"kit: {run['kit_line']}")
    add("players:")
    for p in run["players"]:
        if p.get("fake"):
            add(f"  {p['name']}: a fake player ({p['fake']}), no model")
        else:
            bits = [b for b in (p.get("maker"), p.get("model"),
                                p.get("version")) if b]
            shown = " ".join("<prompt>" if c == "{prompt}" else c
                             for c in p["cmd"])
            what = " · ".join(bits) or "unknown"
            add("  " + p["name"] + ": " + what + " · " + shown)
    s = run["settings"]
    memory = "off" if not s["memory"] else (
        "all partners" if s["carry"] else "this partner")
    add("settings: {} games a pairing · {} things · up to {} turns · memory "
        "{} · understood: {} · English control {} · {}".format(
            s["rounds"], s["things"], s["max_turns"], memory,
            s["understood"], "on" if s["english"] else "off",
            "at most {} words a message".format(s["max_words"])
            if s.get("max_words") else "no word cap"))
    add("Nobody's words here were edited. 'meant' and 'understood' were "
        "never shown to the other player, or to the speaker again.")
    asides = [(g["n"], a) for g in games for a in g["asides"]]
    stops = [g for g in games if g["status"] == "stopped"]
    if asides or stops:
        add("")
        add("READ BEFORE PUBLISHING ANYTHING: a player stepped outside the "
            "game.")
        for g in stops:
            add(f"  game {g['n']}: {g['stop']['by']} stopped: "
                f"{g['stop']['why']}")
        for n, a in asides:
            add(f"  game {n}: {a['by']} said aside: {a['text']}")
    for g in games:
        add("")
        add("-" * 60)
        add(f"GAME {g['n']} · {g['seer']} sees, {g['setter']} sets · "
            f"{'English (control)' if g['mode'] == 'english' else 'Gaberil'}")
        add("scene:   " + ", ".join(
            t + ("*" if t == g["scene"]["lit"] else "")
            for t in g["scene"]["order"]) + "   (* lit)")
        add("jumbled: " + ", ".join(g["jumbled"]))
        for m in g["messages"]:
            first, *rest = m["text"].split("\n")
            add(f"{m['turn']:>3} {m['by']}: {first}")
            for row in rest:
                add(f"      {row}")
            if g["mode"] != "english":
                add(f"      meant: {m.get('meant', '')}")
                if "understood" in m:
                    add(f"      understood ({m['understood_by']}): "
                        f"{m['understood']}")
                notes = m.get("notes") or {}
                flags = []
                if notes.get("gaps"):
                    flags.append("gaps: " + ", ".join(
                        f"[{x}]" for x in notes["gaps"]))
                if m.get("over_cap"):
                    flags.append(f"{m['words']} words, over the cap")
                if notes.get("joins"):
                    flags.append("joined: " + ", ".join(
                        f"{w} ({' + '.join(ps)})"
                        for w, ps in notes["joins"].items()))
                if notes.get("not_in_kit"):
                    flags.append("not in the kit: "
                                 + ", ".join(notes["not_in_kit"]))
                if flags:
                    add("      " + " · ".join(flags))
        if g["status"] == "stopped":
            add(f"stopped by {g['stop']['by']}: {g['stop']['why']}")
        elif g["status"] == "unreadable":
            add(f"ended: {g['unreadable']['by']}'s reply could not be read "
                "(it is in the .jsonl)")
        elif g["status"] == "error":
            add(f"ended: {g['error']}")
        else:
            final = g["final"] or {}
            add("set as:  " + ", ".join(
                str(t) + ("*" if str(t) == str(final.get("lit")) else "")
                for t in final.get("order") or []) + (
                    "   (ran out of turns)" if g.get("ran_out") else ""))
            add("result:  " + result_line(g["result"]))
    add("")
    add("-" * 60)
    add("SUMMARY (the results measure the language, not the players)")
    by_pair = collections.OrderedDict()
    for g in games:
        by_pair.setdefault((g["seer"], g["setter"], g["mode"]), []).append(g)
    for (a, b, mode), gs in by_pair.items():
        done = [g for g in gs if g["status"] == "played"]
        exact = sum(1 for g in done if g["result"]["exact"])
        placed = sum(g["result"]["in_place"] for g in done)
        of = sum(g["result"]["of"] for g in done)
        add(f"  {a} -> {b} ({mode}): {len(done)} played, {exact} exact, "
            f"{placed} of {of} in place")
    gaps = collections.Counter(
        x.strip().lower() for g in games for m in g["messages"]
        for x in (m.get("notes") or {}).get("gaps", []))
    if gaps:
        add("  what the language lacked (bracketed English, by count): "
            + ", ".join(f"{k} ×{v}" for k, v in gaps.most_common()))
    joined = collections.Counter(
        f"{w} ({' + '.join(ps)})" for g in games for m in g["messages"]
        for w, ps in ((m.get("notes") or {}).get("joins") or {}).items())
    if joined:
        add("  new joins of words that exist: "
            + ", ".join(f"{k} ×{v}" for k, v in joined.most_common()))
    unknown = collections.Counter(
        x for g in games for m in g["messages"]
        for x in (m.get("notes") or {}).get("not_in_kit", []))
    if unknown:
        add("  words the kit cannot account for: "
            + ", ".join(f"{k} ×{v}" for k, v in unknown.most_common()))
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ main

def split_names(values):
    names = []
    for value in values or []:
        names.extend(x.strip() for x in value.split(",") if x.strip())
    return names


def pairings(players, only=None):
    pairs = list(itertools.permutations(players, 2))
    if only:
        wanted = {tuple(x.strip() for x in p.split(">")) for p in only}
        pairs = [(a, b) for a, b in pairs if (a.name, b.name) in wanted]
    return pairs


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Run Gaberil speaking games between command-line agents.")
    ap.add_argument("--players", nargs="+", required=True,
                    help="two or more, e.g. claude,gemini,chatgpt "
                         "(also: codex, agy, fake)")
    ap.add_argument("--rounds", type=int, default=3,
                    help="games for each pairing; the same things in a new "
                         "arrangement each time (default 3)")
    ap.add_argument("--output", default="gaberil.txt",
                    help="where the report goes; .jsonl and .kit.txt land "
                         "beside it")
    ap.add_argument("--kit", help="a kit file; fetched fresh if not given")
    ap.add_argument("--things", type=int, default=5, choices=range(3, 9),
                    metavar="3-8", help="things in a scene (default 5)")
    ap.add_argument("--max-turns", type=int, default=8,
                    help="messages before the setter must answer (default 8)")
    ap.add_argument("--max-words", type=int, default=0,
                    help="the channel carries at most this many words a "
                         "message, so a scene cannot be sent as one list "
                         "(default: no cap)")
    ap.add_argument("--model", action="append", metavar="NAME=MODEL",
                    help="the model a player runs, e.g. claude=opus "
                         "(repeatable, or comma-separated)")
    ap.add_argument("--extra", action="append", metavar="NAME=FLAGS",
                    help="more flags for a player's command, e.g. "
                         "claude='--effort low' (repeatable)")
    ap.add_argument("--seed", type=int, help="for the scenes")
    ap.add_argument("--pairs", nargs="+",
                    help="only these pairings, as seer>setter")
    ap.add_argument("--no-memory", action="store_true",
                    help="players are not shown their earlier games")
    ap.add_argument("--carry", action="store_true",
                    help="players are shown their earlier games with every "
                         "partner, not only this one")
    ap.add_argument("--understood", choices=("fork", "inline", "off"),
                    default="fork",
                    help="how the listener is asked what they understood: "
                         "fork = a separate call that plays no turn "
                         "(default); inline = at the start of their own "
                         "turn, in the same reply; off = not at all")
    ap.add_argument("--no-probe", action="store_true",
                    help="the same as --understood off")
    ap.add_argument("--no-english", action="store_true",
                    help="skip the one English control game per pairing")
    ap.add_argument("--players-file",
                    help="JSON: your own commands, models and names")
    ap.add_argument("--prompt-file", default=os.path.join(HERE, "players.txt"),
                    help="what every player is told first")
    ap.add_argument("--operator", default="The person running this game",
                    help="who reads the asides; named to the players")
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--continue-after-stop", action="store_true",
                    help="keep playing the other games after a player stops "
                         "one (default: the whole run ends, so you read it)")
    ap.add_argument("--quiet", action="store_true",
                    help="print one line per game instead of every turn")
    ap.add_argument("--dry-run", action="store_true",
                    help="print the first prompt a player would get, and "
                         "stop")
    args = ap.parse_args(argv)
    global QUIET
    QUIET = args.quiet
    if args.no_probe:
        args.understood = "off"
    args.no_probe = args.understood != "fork"  # only a fork costs calls

    try:
        players = load_players(split_names(args.players), args.players_file,
                               args.timeout,
                               name_values(args.model, "model"),
                               name_values(args.extra, "extra"))
    except (PlayerError, OSError, ValueError) as err:
        print(err, file=sys.stderr)
        return 2
    missing = [p.name for p in players if not p.fake
               and not shutil.which(p.spec["cmd"][0])]
    if missing and not args.dry_run:
        print("Not installed or not on PATH: " + ", ".join(missing),
              file=sys.stderr)
        return 2

    output = os.path.abspath(os.path.expanduser(args.output))
    stem = os.path.splitext(output)[0]
    os.makedirs(os.path.dirname(output), exist_ok=True)
    kit_copy = stem + ".kit.txt"
    if args.kit:
        shutil.copyfile(os.path.expanduser(args.kit), kit_copy)
    else:
        code = gl.cmd_fetch(kit_copy)
        if code != 0:
            return code
    kit = gl.Kit(kit_copy)
    if not kit.words:
        print(f"{kit_copy} has no words in it.", file=sys.stderr)
        return 2
    kit_line = next((r.strip() for r in kit.text.splitlines()[:4]
                     if re.search(r"\d{4}-\d{2}-\d{2}", r)),
                    f"{len(kit.words)} words")
    base = read_base(args.prompt_file, args.operator)
    seed = args.seed if args.seed is not None else random.randrange(10 ** 6)
    rng = random.Random(seed)
    pairs = pairings(players, args.pairs)
    if not pairs:
        print("No pairings to play.", file=sys.stderr)
        return 2

    if args.dry_run:
        seer, setter = pairs[0]
        scene, jumbled = arrange(rng, choose_things(rng, args.things))
        print(build_prompt(base, kit, "gaberil", "seer", seer.name, scene,
                           jumbled, [], "", "turn", args.max_words))
        print("command: " + " ".join(
            "<prompt>" if c == "{prompt}" else c
            for c in (seer.command() if not seer.fake else ["(fake)"])),
            file=sys.stderr)
        return 0

    started = datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%MZ")
    run = {"started": started, "seed": seed, "kit_line": kit_line,
           "kit_file": kit_copy, "operator": args.operator,
           "players": [p.describe() for p in players],
           "settings": {"rounds": args.rounds, "things": args.things,
                        "max_turns": args.max_turns,
                        "max_words": args.max_words,
                        "memory": not args.no_memory, "carry": args.carry,
                        "understood": args.understood,
                        "english": not args.no_english}}
    jsonl = open(stem + ".jsonl", "w", encoding="utf-8")

    def log(event, data):
        jsonl.write(json.dumps({"event": event, **data},
                               ensure_ascii=False) + "\n")
        jsonl.flush()

    log("run_start", run)
    games = []
    stopped = False
    per_pair = args.rounds + (0 if args.no_english else 1)
    total = len(pairs) * per_pair
    most = len(pairs) * (
        args.rounds * (args.max_turns * ((1 if args.no_probe else 2)
                                         + (1 if args.max_words else 0)) + 1)
        + (0 if args.no_english
           else args.max_turns * (2 if args.max_words else 1) + 1))
    print(f"{len(pairs)} pairings x {per_pair} games = {total} games, at "
          f"most {most} calls. Each call can take a minute or more.\n"
          f"Events as they happen: {stem}.jsonl   (Ctrl-C stops and keeps "
          "what there is)", file=sys.stderr, flush=True)

    def memories_for(a, b):
        if args.no_memory:
            return {}
        out = {}
        for me, other in ((a, b), (b, a)):
            mine = [g for g in games if g["mode"] == "gaberil"
                    and g["status"] == "played"
                    and me.name in (g["seer"], g["setter"])
                    and (args.carry
                         or other.name in (g["seer"], g["setter"]))]
            out[me.name] = memory_text(mine, me.name)
        return out

    try:
        for seer, setter in pairs:
            things = choose_things(rng, args.things)
            plan = ["gaberil"] * args.rounds
            if not args.no_english:
                plan.append("english")  # last, so it cannot seed the Gaberil
            for mode in plan:
                scene, jumbled = arrange(rng, things)
                cfg = {"mode": mode, "max_turns": args.max_turns,
                       "understood": args.understood,
                       "max_words": args.max_words,
                       "of": f" of {total}"}
                memories = memories_for(seer, setter) \
                    if mode == "gaberil" else {}
                game = play_game(len(games) + 1, seer, setter, scene,
                                 jumbled, cfg, kit, base, memories, log)
                games.append(game)
                print(f"game {game['n']} of {total}: {seer.name} -> "
                      f"{setter.name} ({mode}): {game['status']}, "
                      f"{result_line(game['result'])}", file=sys.stderr,
                      flush=True)
                if game["status"] == "stopped" \
                        and not args.continue_after_stop:
                    stopped = True
                    break
            if stopped:
                break
    except KeyboardInterrupt:
        print("Interrupted. Writing what there is.", file=sys.stderr)
    finally:
        log("run_end", {"games": len(games), "stopped": stopped})
        jsonl.close()
        with open(output, "w", encoding="utf-8") as fh:
            fh.write(report(run, games))
    print(f"Report: {output}\nEvents: {stem}.jsonl\nKit:    {kit_copy}",
          file=sys.stderr)
    if stopped:
        print("A player stopped a game, so the run ended there. Read the "
              "report before you go on.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
