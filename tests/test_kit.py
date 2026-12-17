"""Tests for the dataset kit as living code.

The kit's scripts can change. What must not drift is what they produce for
runs that have already happened: the notes the pilot players were given.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(os.path.dirname(HERE), "dataset", "gaberil-dataset-kit")
NOTES = ("pilot", "pilot-mixed", "pilot-cli")
NODE = shutil.which("node")


def read(*parts):
    with open(os.path.join(KIT, *parts), encoding="utf-8") as fh:
        return fh.read()


class TheNotes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="gaberil-kit-test-")
        cls.made = subprocess.run(
            [sys.executable, os.path.join(KIT, "make_prompts.py"), "--out",
             cls.tmp], capture_output=True, text=True, timeout=120)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_the_generator_still_makes_every_note_byte_for_byte(self):
        """If this fails, make_prompts.py no longer says what the players
        of an earlier run were told."""
        self.assertEqual(self.made.returncode, 0, self.made.stderr)
        for folder in NOTES:
            kept = sorted(os.listdir(os.path.join(KIT, folder)))
            made = sorted(os.listdir(os.path.join(self.tmp, folder)))
            self.assertEqual(kept, made, folder)
            self.assertEqual(len(kept), 69)
            for name in kept:
                with open(os.path.join(KIT, folder, name), "rb") as a, \
                        open(os.path.join(self.tmp, folder, name), "rb") as b:
                    self.assertEqual(a.read(), b.read(), f"{folder}/{name}")

    def test_the_three_sets_differ_only_in_travel_and_thinking(self):
        plain = read("pilot", "talk-everyday-2-gaberil-A.txt")
        mixed = read("pilot-mixed", "talk-everyday-2-gaberil-A.txt")
        cli = read("pilot-cli", "talk-everyday-2-gaberil-A.txt")
        both = (" The two of you may be different models, made by different "
                "companies.")
        hf = (" What you write passes through Hugging Face and the companies "
              "that run the models.")
        tools = (" What you write passes through command-line tools on the "
                 "computer of the person running this exchange, and through "
                 "the companies that run the models. For some players the "
                 "tool adds instructions of its own and offers tools that are "
                 "not needed here; you can leave them alone.")
        self.assertEqual(mixed.replace(both + hf, ""), plain)
        asked = "We have asked for little or no private thinking"
        where = ("Where the tool lets us, we have asked for little or no "
                 "private thinking")
        self.assertEqual(cli.count(where), 1)
        self.assertEqual(cli.replace(both + tools, "").replace(where, asked),
                         plain)
        self.assertNotIn("Hugging Face", cli)

    def test_one_manifest_and_one_word_list_for_all(self):
        with open(os.path.join(KIT, "wordlist-frozen.txt"), "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        first = read("pilot", "manifest.json")
        for folder in NOTES:
            self.assertEqual(read(folder, "manifest.json"), first)
            self.assertEqual(json.loads(read(folder, "manifest.json"))
                             ["wordlist_sha256"], digest)


@unittest.skipUnless(NODE, "Node is not installed")
class TheScript(unittest.TestCase):
    def test_pretend_players_run_an_exchange_to_its_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            done = subprocess.run(
                [NODE, os.path.join(KIT, "run.mjs"), "--fake", "--out",
                 os.path.join(tmp, "runs"), "--spent",
                 os.path.join(tmp, "spent.jsonl"), "rebuild-1-gaberil",
                 "talk-everyday-2-english"],
                capture_output=True, text=True, timeout=120)
            self.assertEqual(done.returncode, 0, done.stderr)
            for name in ("rebuild-1-gaberil", "talk-everyday-2-english"):
                with open(os.path.join(tmp, "runs", name, "exchange.json"),
                          encoding="utf-8") as fh:
                    record = json.load(fh)
                self.assertEqual(record["ended"], "finished")
                self.assertEqual(record["use"], "publish")
                self.assertEqual(record["prompt_version"], 6)


if __name__ == "__main__":
    unittest.main()
