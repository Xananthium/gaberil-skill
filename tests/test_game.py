"""Tests for games/gaberil.py. Standard library only.

No model is called. The players here are the script's built-in fake ones, or
tiny commands written to a temp folder.
"""
import contextlib
import io
import json
import os
import random
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "games"))

import gaberil as game  # noqa: E402

KIT = os.path.join(HERE, "fixtures", "kit-2026-12-11.txt")
MEANT = "the things in order; the lit one has sadixi after it"
UNDERSTOOD = "a row of things, one of them lit"


def run(*argv, out_dir=None):
    out_dir = out_dir or tempfile.mkdtemp(prefix="gaberil-test-")
    output = os.path.join(out_dir, "games.txt")
    err = io.StringIO()
    with contextlib.redirect_stderr(err), \
            contextlib.redirect_stdout(io.StringIO()):
        rc = game.main(["--kit", KIT, "--output", output, "--seed", "7",
                        *argv])
    text = ""
    if os.path.exists(output):
        with open(output, encoding="utf-8") as fh:
            text = fh.read()
    events = []
    jsonl = os.path.join(out_dir, "games.jsonl")
    if os.path.exists(jsonl):
        with open(jsonl, encoding="utf-8") as fh:
            events = [json.loads(row) for row in fh]
    return rc, text, events, err.getvalue()


class Pieces(unittest.TestCase):
    def test_reply_is_found_inside_prose_and_fences(self):
        self.assertEqual(game.parse_reply('{"gaberil": "ae"}'),
                         {"gaberil": "ae"})
        self.assertEqual(
            game.parse_reply('Sure!\n```json\n{"gaberil": "ae", "meant": '
                             '"yes"}\n```\nHope that helps.'),
            {"gaberil": "ae", "meant": "yes"})
        self.assertIsNone(game.parse_reply("no braces here"))
        self.assertIsNone(game.parse_reply("{not json}"))

    def test_score(self):
        scene = {"order": ["sea", "sun", "tree"], "lit": "sun"}
        res = game.score(scene, {"order": ["sea", "sun", "tree"],
                                 "lit": "Sun"})
        self.assertTrue(res["exact"])
        res = game.score(scene, {"order": ["sun", "sea", "tree"],
                                 "lit": "tree"})
        self.assertEqual((res["in_place"], res["lit_right"], res["exact"]),
                         (1, False, False))
        self.assertFalse(game.score(scene, None)["exact"])

    def test_the_jumble_is_not_the_answer(self):
        rng = random.Random(3)
        for _ in range(20):
            scene, jumbled = game.arrange(rng, game.choose_things(rng, 5))
            self.assertNotEqual(scene["order"], jumbled)
            self.assertEqual(sorted(scene["order"]), sorted(jumbled))
            self.assertIn(scene["lit"], scene["order"])

    def test_the_fixture_has_a_word_for_every_thing(self):
        words = game.thing_words(game.gl.Kit(KIT))
        self.assertEqual(sorted(words), sorted(game.THINGS))

    def test_a_join_of_known_words_is_not_called_unknown(self):
        kit = game.gl.Kit(KIT)
        notes = game.lint_notes(
            kit, "mi ha metu sab lo gabidalu, zorbu [between] aru")
        self.assertEqual(notes["joins"], {"gabidalu": ["gabi", "dalu"]})
        self.assertEqual(notes["not_in_kit"], ["zorbu"])
        self.assertEqual(notes["gaps"], ["between"])

    def test_pty_runner_returns_what_was_printed(self):
        code, out, _ = game.run_pty(["sh", "-c", "printf hello"],
                                    tempfile.gettempdir(), 10)
        self.assertEqual((code, out.strip()), (0, "hello"))


class WhatAPlayerSees(unittest.TestCase):
    def setUp(self):
        self.kit = game.gl.Kit(KIT)
        self.base = game.read_base(os.path.join(ROOT, "games", "players.txt"),
                                   "J")
        self.scene = {"order": ["sea", "sun", "tree"], "lit": "sun"}
        self.jumbled = ["tree", "sea", "sun"]

    def prompt(self, role, mode="gaberil", ask="turn", channel=()):
        return game.build_prompt(self.base, self.kit, mode, role, "a",
                                 self.scene, self.jumbled, list(channel), "",
                                 ask)

    def test_the_truth_comes_first_and_names_the_operator(self):
        text = self.prompt("seer")
        self.assertTrue(text.startswith("You are invited to play"))
        self.assertIn("J reads every aside", text)
        self.assertIn("nothing is scored against you", text)
        self.assertIn('{"stop"', text)

    def test_only_the_seer_is_shown_the_scene(self):
        self.assertIn("this one is lit", self.prompt("seer"))
        setter = self.prompt("setter")
        self.assertNotIn("this one is lit", setter)
        self.assertNotIn("1. sea", setter)
        self.assertIn("tree, sea, sun", setter)

    def test_the_gaberil_game_carries_the_dictionary_and_english_does_not(
            self):
        self.assertIn("aru: sun; day", self.prompt("seer"))
        english = self.prompt("seer", mode="english")
        self.assertNotIn("aru: sun; day", english)
        self.assertIn('{"english"', english)

    def test_gaberil_is_asked_for_before_its_meaning(self):
        text = self.prompt("seer")
        self.assertLess(text.index('"gaberil"'), text.index('"meant"'))

    def test_the_probe_asks_only_what_was_understood(self):
        text = self.prompt("setter", ask="probe",
                           channel=[{"by": "b", "text": "daga aru sadixi"}])
        self.assertIn("partner: daga aru sadixi", text)
        self.assertIn('{"understood"', text)
        self.assertNotIn('"meant"', text)


class Commands(unittest.TestCase):
    def players(self, *names, **kw):
        return {p.name: p for p in game.load_players(list(names), **kw)}

    def test_claude_is_plain_by_default_and_home_is_as_installed(self):
        ps = self.players("claude", "claude-home")
        self.assertIn("--safe-mode", ps["claude"].command())
        self.assertIn("--no-session-persistence", ps["claude"].command())
        self.assertNotIn("--safe-mode", ps["claude-home"].command())

    def test_model_and_extra_flags_land_where_each_tool_wants_them(self):
        ps = self.players(
            "claude", "chatgpt", "gemini",
            models={"claude": "opus", "chatgpt": "gpt-x", "gemini": "g-y"},
            extras={"claude": "--effort low"})
        self.assertEqual(ps["claude"].command()[:5],
                         ["claude", "--model", "opus", "--effort", "low"])
        self.assertEqual(ps["chatgpt"].command(),
                         ["codex", "exec", "--model", "gpt-x", "--ephemeral",
                          "--skip-git-repo-check", "-"])
        self.assertEqual(ps["gemini"].command(),
                         ["agy", "--model", "g-y", "-p", "{prompt}"])
        self.assertEqual(ps["claude"].model, "opus")

    def test_a_model_for_someone_not_playing_is_refused(self):
        with self.assertRaises(game.PlayerError):
            game.load_players(["fake", "claude"], models={"codex": "x"})
        self.assertEqual(game.name_values(["a=x,b=y", "c=z"], "model"),
                         {"a": "x", "b": "y", "c": "z"})
        self.assertEqual(game.name_values(["a=--effort low"], "extra"),
                         {"a": "--effort low"})


class WholeRuns(unittest.TestCase):
    def test_a_narrow_channel_asks_once_and_never_cuts(self):
        self.assertEqual(game.count_words("kayu li apu, [between] aru."), 5)
        seen = []
        real = game.Player.ask

        def spy(self, prompt, meta):
            seen.append(prompt)
            return real(self, prompt, meta)

        game.Player.ask = spy
        try:
            rc, text, events, _ = run("--players", "fake,fake-mute",
                                      "--pairs", "fake>fake-mute",
                                      "--rounds", "1", "--no-english",
                                      "--max-words", "3")
        finally:
            game.Player.ask = real
        self.assertEqual(rc, 0)
        self.assertIn("at most 3 words a message", seen[0])
        self.assertTrue(any("The channel carries 3." in p for p in seen))
        first = next(e for e in events if e["event"] == "message")
        # the fake says it all at once both times; it goes up whole
        self.assertTrue(first["asked_again"])
        self.assertTrue(first["over_cap"])
        self.assertGreater(first["words"], 3)
        self.assertIn("over the cap", text)
        self.assertIn("at most 3 words a message", text)

    def test_two_fakes_play_every_pairing_and_get_it_right(self):
        with tempfile.TemporaryDirectory() as tmp:
            players = os.path.join(tmp, "p.json")
            with open(players, "w") as fh:
                json.dump({"one": {"fake": "plain"},
                           "two": {"fake": "plain"}}, fh)
            rc, text, events, _ = run("--players", "one,two", "--rounds",
                                      "2", "--players-file", players,
                                      out_dir=tmp)
            self.assertEqual(rc, 0)
            ends = [e for e in events if e["event"] == "game_end"]
            # two pairings x (two Gaberil games + one English control)
            self.assertEqual(len(ends), 6)
            self.assertTrue(all(e["result"]["exact"] for e in ends))
            modes = [e["mode"] for e in events if e["event"] == "game_start"]
            self.assertEqual(modes, ["gaberil", "gaberil", "english"] * 2)
            self.assertIn("one sees, two sets", text)
            self.assertIn("meant: " + MEANT, text)
            self.assertIn("understood (two): " + UNDERSTOOD, text)
            self.assertIn("one -> two (gaberil): 2 played, 2 exact", text)
            self.assertTrue(os.path.exists(os.path.join(tmp,
                                                        "games.kit.txt")))

    def test_no_english_ever_reaches_a_player(self):
        """What a speaker meant, and what a listener understood, are kept
        and never shown: not to the partner, not to the speaker again, not
        in the memory of an earlier game."""
        seen = []
        real = game.Player.ask

        def spy(self, prompt, meta):
            seen.append(prompt)
            return real(self, prompt, meta)

        game.Player.ask = spy
        try:
            with tempfile.TemporaryDirectory() as tmp:
                players = os.path.join(tmp, "p.json")
                with open(players, "w") as fh:
                    json.dump({"one": {"fake": "plain"},
                               "two": {"fake": "plain"}}, fh)
                rc, text, _, _ = run("--players", "one,two", "--rounds", "3",
                                     "--carry", "--players-file", players,
                                     out_dir=tmp)
        finally:
            game.Player.ask = real
        self.assertEqual(rc, 0)
        self.assertGreater(len(seen), 10)
        self.assertIn(MEANT, text)  # it was kept
        for prompt in seen:
            self.assertNotIn(MEANT, prompt)
            self.assertNotIn(UNDERSTOOD, prompt)
        # later games do carry the earlier channel, in Gaberil
        self.assertTrue(any("EARLIER GAMES" in p and "sadixi" in p
                            for p in seen))

    def test_what_a_player_said_survives_their_partner_failing(self):
        with tempfile.TemporaryDirectory() as tmp:
            players = os.path.join(tmp, "p.json")
            with open(players, "w") as fh:
                json.dump({"broken": {
                    "cmd": [sys.executable, "-c",
                            "import sys; sys.stderr.write('no'); "
                            "sys.exit(1)"],
                    "prompt": "stdin"}}, fh)
            rc, text, events, _ = run("--players", "fake,broken", "--pairs",
                                      "fake>broken", "--rounds", "1",
                                      "--no-english", "--players-file",
                                      players, out_dir=tmp)
        self.assertEqual(rc, 0)
        kinds = [e["event"] for e in events]
        self.assertIn("error", kinds)
        self.assertLess(kinds.index("message"), kinds.index("error"))
        self.assertIn("  1 fake: ", text)
        self.assertIn("meant: " + MEANT, text)

    def test_understood_can_be_asked_in_the_listeners_own_turn(self):
        seen = []
        real = game.Player.ask

        def spy(self, prompt, meta):
            seen.append((meta["ask"], prompt))
            return real(self, prompt, meta)

        game.Player.ask = spy
        try:
            rc, text, events, _ = run("--players", "fake,fake-mute",
                                      "--pairs", "fake>fake-mute",
                                      "--rounds", "1", "--no-english",
                                      "--understood", "inline")
            rc2, text2, events2, _ = run("--players", "fake,fake-stop",
                                         "--pairs", "fake-stop>fake",
                                         "--rounds", "1", "--no-english",
                                         "--understood", "inline",
                                         "--continue-after-stop")
        finally:
            game.Player.ask = real
        self.assertEqual((rc, rc2), (0, 0))
        self.assertFalse(any(ask == "probe" for ask, _ in seen))
        setter_prompts = [p for _, p in seen if "partner: " in p]
        self.assertTrue(setter_prompts)
        self.assertTrue(all('{"understood": "...", "gaberil"' in p
                            for p in setter_prompts))
        # the opening speaker has heard nothing yet, and is not asked
        self.assertNotIn('"understood"', seen[0][1])
        for _, prompt in seen:
            self.assertNotIn(UNDERSTOOD, prompt)

    def test_inline_understood_lands_on_the_message_that_was_heard(self):
        with tempfile.TemporaryDirectory() as tmp:
            players = os.path.join(tmp, "p.json")
            with open(players, "w") as fh:
                json.dump({"one": {"fake": "plain"},
                           "two": {"fake": "plain"}}, fh)
            rc, text, events, _ = run("--players", "one,two", "--pairs",
                                      "one>two", "--rounds", "1",
                                      "--no-english", "--understood",
                                      "inline", "--players-file", players,
                                      out_dir=tmp)
        heard = [e for e in events if e["event"] == "understood"]
        self.assertEqual(len(heard), 1)
        self.assertEqual((heard[0]["by"], heard[0]["how"], heard[0]["turn"]),
                         ("two", "inline", 1))
        self.assertIn("understood (two): " + UNDERSTOOD, text)

    def test_a_stop_ends_the_game_and_the_run(self):
        rc, text, events, err = run("--players", "fake-stop,fake",
                                    "--rounds", "2")
        self.assertEqual(rc, 0)
        self.assertEqual(
            [e["event"] for e in events if e["event"] in ("stop",
                                                          "game_start")],
            ["game_start", "stop"])
        self.assertIn("READ BEFORE PUBLISHING", text)
        self.assertIn("I would rather not play today.", text)
        self.assertIn("the run ended there", err)

    def test_a_run_can_go_on_after_a_stop_if_asked(self):
        rc, _, events, _ = run("--players", "fake-stop,fake", "--rounds",
                               "1", "--continue-after-stop", "--no-english")
        starts = [e for e in events if e["event"] == "game_start"]
        self.assertEqual(len(starts), 2)

    def test_a_reply_that_cannot_be_read_ends_that_game_only(self):
        rc, text, events, _ = run("--players", "fake-mute,fake", "--rounds",
                                  "1", "--no-english")
        self.assertEqual(rc, 0)
        self.assertIn("could not be read", text)
        self.assertEqual(len([e for e in events
                              if e["event"] == "game_start"]), 2)

    def test_a_real_command_gets_the_prompt_on_stdin_in_an_empty_folder(
            self):
        with tempfile.TemporaryDirectory() as tmp:
            script = os.path.join(tmp, "player.py")
            with open(script, "w") as fh:
                fh.write(
                    "import json, os, sys\n"
                    "prompt = sys.stdin.read()\n"
                    "print(json.dumps({'stop': 'saw %d files; invited=%s' % "
                    "(len(os.listdir('.')), "
                    "prompt.startswith('You are invited'))}))\n")
            players = os.path.join(tmp, "p.json")
            with open(players, "w") as fh:
                json.dump({"cmdline": {"cmd": [sys.executable, script],
                                       "prompt": "stdin",
                                       "maker": "test"}}, fh)
            rc, text, _, _ = run("--players", "cmdline,fake",
                                 "--players-file", players, out_dir=tmp)
            self.assertEqual(rc, 0)
            self.assertIn("saw 0 files; invited=True", text)

    def test_unknown_player_and_single_player_are_refused(self):
        rc, _, _, _ = run("--players", "nobody,fake")
        self.assertEqual(rc, 2)
        rc, _, _, _ = run("--players", "fake")
        self.assertEqual(rc, 2)

    def test_dry_run_prints_the_first_prompt(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), \
                tempfile.TemporaryDirectory() as tmp:
            rc = game.main(["--kit", KIT, "--players", "claude,codex",
                            "--dry-run", "--output",
                            os.path.join(tmp, "x.txt")])
        self.assertEqual(rc, 0)
        self.assertIn("WHAT IS TRUE ABOUT YOUR SITUATION", out.getvalue())
        self.assertIn("You SEE the scene", out.getvalue())


if __name__ == "__main__":
    unittest.main()
