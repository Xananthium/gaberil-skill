"""Tests for the kit's command-line players (cli-players.mjs, run.mjs).

No model and no real tool is called. The three tools are replaced by
tests/fixtures/fake_agent.py through the GABERIL_CLI_<TOOL>_BIN variables.
The tests need Node, which the kit itself needs; without it they are skipped.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KIT = os.path.join(ROOT, "dataset", "gaberil-dataset-kit")
CLI = os.path.join(KIT, "run.mjs")
NODE = shutil.which("node")
KEPT_BACK = "(kept back)"


def write_fake(folder):
    """An executable that runs the pretend agent with this Python."""
    path = os.path.join(folder, "fake-agent")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("#!/bin/sh\nexec %s %s \"$@\"\n" % (
            sys.executable, os.path.join(HERE, "fixtures", "fake_agent.py")))
    os.chmod(path, 0o755)
    return path


def kit_files():
    return sorted(os.path.join(r, f) for r, _, fs in os.walk(KIT) for f in fs)


@unittest.skipUnless(NODE, "Node is not installed")
class CommandLinePlayers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="gaberil-cli-test-")
        self.log = os.path.join(self.tmp, "seen.jsonl")
        fake = write_fake(self.tmp)
        self.env = dict(os.environ, FAKE_AGENT_LOG=self.log,
                        GABERIL_CLI_CLAUDE_BIN=fake,
                        GABERIL_CLI_CODEX_BIN=fake,
                        GABERIL_CLI_AGY_BIN=fake,
                        GABERIL_CLI_PYTHON=sys.executable)
        self.before = kit_files()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        # with --out and --spent set, nothing is written into the kit's folder
        self.assertEqual(kit_files(), self.before)

    def run_cli(self, *args, env=None):
        done = subprocess.run(
            [NODE, CLI, "--out", os.path.join(self.tmp, "runs"), "--spent",
             os.path.join(self.tmp, "spent.jsonl"), *args],
            capture_output=True, text=True, timeout=120,
            env={**self.env, **(env or {})})
        return done.returncode, done.stdout + done.stderr

    def seen_or_none(self):
        return self.seen() if os.path.exists(self.log) else []

    def seen(self):
        with open(self.log, encoding="utf-8") as fh:
            rows = [json.loads(row) for row in fh]
        return [r for r in rows if r["argv"] != ["--version"]]

    def exchange(self, name):
        folder = os.path.join(self.tmp, "runs", name)
        with open(os.path.join(folder, "exchange.json"), encoding="utf-8") as fh:
            record = json.load(fh)
        with open(os.path.join(folder, "turns.jsonl"), encoding="utf-8") as fh:
            turns = [json.loads(row) for row in fh if row.strip()]
        return record, turns

    def test_claude_and_agy_play_an_exchange_to_its_end(self):
        rc, out = self.run_cli("--model", "cli:claude@claude-sonnet-5-5",
                               "--model-b", "cli:agy",
                               "talk-everyday-2-gaberil")
        self.assertEqual(rc, 0, out)
        record, turns = self.exchange("talk-everyday-2-gaberil")
        self.assertEqual((record["ended"], record["use"]),
                         ("finished", "publish"))
        self.assertEqual(record["models"],
                         {"A": "cli:claude@claude-sonnet-5-5", "B": "cli:agy"})
        self.assertEqual(record["thinking"]["A"], "low effort, not kept")
        self.assertEqual(record["thinking"]["B"],
                         "the tool's own setting, not kept")
        self.assertEqual(record["transport"], "command-line tools")
        self.assertEqual(record["notes"], "pilot-cli")
        self.assertEqual(record["tools"]["A"]["system_prompt"],
                         "the note only")
        self.assertEqual(record["tools"]["B"]["model"], "the tool's default")
        self.assertEqual(record["tools"]["A"]["version"], "fake-agent 0.0")
        self.assertEqual([t["message"] for t in turns],
                         ["rojie, pukolipuko"] * 2)
        self.assertEqual(turns[0]["meant"], "hello friend " + KEPT_BACK)

    def test_what_each_tool_is_given(self):
        self.run_cli("--model", "cli:claude@claude-sonnet-5-5", "--model-b",
                     "cli:agy", "talk-everyday-2-gaberil")
        calls = self.seen()
        claude = [c for c in calls if c["system"]]
        agy = [c for c in calls if c["arg_prompt"]]
        self.assertTrue(claude and agy)
        for c in claude:
            # the note is the whole system prompt; no tools; no machine setup
            self.assertTrue(c["system"].startswith("Hello. Please read this"))
            self.assertIn("--safe-mode", c["argv"])
            self.assertIn("--no-session-persistence", c["argv"])
            self.assertEqual(c["argv"][c["argv"].index("--tools") + 1], "")
            self.assertEqual(c["argv"][c["argv"].index("--model") + 1],
                             "claude-sonnet-5-5")
            self.assertNotIn("Hello. Please read this", c["stdin"])
        self.assertIn("MESSAGES SO FAR", claude[0]["stdin"])
        for c in agy:
            # agy keeps its own instructions; the note leads the prompt
            self.assertTrue(c["arg_prompt"].startswith("Hello. Please read"))
            self.assertTrue(c["on_terminal"])
            self.assertNotIn("--model", c["argv"])
        for c in calls:
            self.assertEqual(c["files_here"], [])  # an empty folder each call

    def test_the_note_says_truthfully_how_the_words_travel(self):
        self.run_cli("--model", "cli:claude", "--model-b", "cli:agy",
                     "talk-everyday-2-gaberil")
        for c in self.seen():
            note = c["system"] or c["arg_prompt"]
            self.assertNotIn("Hugging Face", note)
            self.assertIn("passes through command-line tools on the computer "
                          "of the person running this exchange", note)

    def test_no_kept_back_english_reaches_any_player(self):
        self.run_cli("--model", "cli:claude", "--model-b", "cli:codex",
                     "talk-everyday-2-gaberil")
        calls = self.seen()
        self.assertGreaterEqual(len(calls), 6)
        for c in calls:
            everything = c["system"] + c["stdin"] + c["arg_prompt"]
            self.assertNotIn(KEPT_BACK, everything)
        # the partner's MESSAGE did arrive
        self.assertTrue(any("Partner: rojie, pukolipuko" in c["stdin"]
                            for c in calls))

    def test_codex_gets_the_note_at_the_front_of_stdin(self):
        rc, out = self.run_cli("--model", "cli:codex@gpt-x", "--model-b",
                               "cli:codex@gpt-x", "talk-everyday-2-gaberil",
                               env={"GABERIL_CLI_CODEX_FLAGS": "-c x=1"})
        self.assertEqual(rc, 0, out)
        first = self.seen()[0]
        self.assertEqual(first["argv"],
                         ["exec", "--ephemeral", "--skip-git-repo-check",
                          "--model", "gpt-x", "-c", "x=1", "-"])
        self.assertTrue(first["stdin"].startswith("Hello. Please read this"))
        self.assertIn("MESSAGES SO FAR", first["stdin"])
        record, _ = self.exchange("talk-everyday-2-gaberil")
        self.assertEqual(record["tools"]["A"]["extra_flags"], ["-c", "x=1"])

    def test_the_debrief_carries_the_players_own_earlier_answer(self):
        self.run_cli("--model", "cli:codex", "--model-b", "cli:codex",
                     "talk-everyday-2-gaberil")
        asked = [c for c in self.seen()
                 if "May we use your exchange" in c["stdin"]]
        self.assertEqual(len(asked), 2)
        for c in asked:
            self.assertIn("EARLIER, YOU ANSWERED:\nIt was fine.", c["stdin"])

    def test_the_notes_have_to_match_the_players(self):
        for folder in ("pilot", "pilot-mixed"):
            rc, out = self.run_cli("--pilot", folder, "--model", "cli:claude",
                                   "--model-b", "cli:agy",
                                   "talk-everyday-2-gaberil")
            self.assertEqual(rc, 1)
            self.assertIn("need the notes in pilot-cli", out)
        rc, out = self.run_cli("--pilot", "pilot-cli", "--fake",
                               "rebuild-1-gaberil")
        self.assertEqual(rc, 1)
        self.assertIn("would not be true here", out)
        self.assertEqual(self.seen_or_none(), [])

    def test_a_limit_on_calls_stops_the_run(self):
        rc, out = self.run_cli("--calls", "1", "--model", "cli:claude",
                               "--model-b", "cli:codex",
                               "talk-everyday-2-gaberil")
        self.assertEqual(rc, 3)
        self.assertIn("--calls", out)
        self.assertEqual(len(self.seen()), 1)

    def test_a_missing_tool_is_said_plainly(self):
        rc, out = self.run_cli("--model", "cli:claude", "--model-b",
                               "cli:codex", "talk-everyday-2-gaberil",
                               env={"GABERIL_CLI_CLAUDE_BIN":
                                    os.path.join(self.tmp, "no-such-tool")})
        self.assertEqual(rc, 1)
        self.assertIn("is not installed or not on PATH", out)

    def test_the_kits_own_pretend_players_still_run(self):
        rc, out = self.run_cli("--fake", "rebuild-1-gaberil")
        self.assertEqual(rc, 0, out)
        record, _ = self.exchange("rebuild-1-gaberil")
        self.assertEqual(record["ended"], "finished")
        self.assertNotIn("transport", record)
        self.assertEqual(record["notes"], "pilot")

    def test_an_unknown_tool_is_not_a_model(self):
        rc, out = self.run_cli("--model", "cli:gpt", "talk-everyday-2-gaberil")
        self.assertEqual(rc, 1)
        self.assertIn("no price on file for cli:gpt", out)


if __name__ == "__main__":
    unittest.main()
