import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[1] / "dataset/gaberil-dataset-kit"


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class Receipts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.games = self.root / "gaberil-games-sam.json"
        self.receipt = self.games.with_suffix(".json.receipt.json")
        for name, choice in [("full", "YES"), ("numbers", "COUNTS ONLY")]:
            folder = self.root / "runs" / name
            folder.mkdir(parents=True)
            record = dict(exchange=name, prompt_version=6, notes=name,
                          use="publish" if choice == "YES" else "counts only",
                          after={p: dict(publish=choice, debrief=choice) for p in "AB"})
            (folder / "exchange.json").write_text(json.dumps(record))
            (folder / "turns.jsonl").write_text('{"message":"private phrase"}')
        subprocess.run(["node", KIT / "pack.mjs", "Sam"], cwd=self.root,
                       capture_output=True, check=True, timeout=10)
        shutil.rmtree(self.root / "runs")

    def invoke(self, command, *args, ok=True):
        result = subprocess.run(["node", KIT / "receipt.mjs", command, self.games, *args],
                                cwd=self.root, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode == 0, ok, result.stderr)

    def test_receipt_uses_only_export(self):
        self.invoke("make", "--selection", "examples", "--commit", "a" * 64)
        self.invoke("verify")
        text = self.receipt.read_text()
        self.assertNotIn("private phrase", text)
        self.assertNotIn("numbers", text)
        record = json.loads(text)
        self.assertEqual(record["contributor_reported"], dict(selection="examples", commit="a" * 64))
        summary = record["export"]
        self.assertEqual(summary["sha256"], hashlib.sha256(self.games.read_bytes()).hexdigest())
        self.assertEqual(summary["published_games"], 1)
        self.assertEqual(summary["counts_only_games"], 1)
        self.assertEqual(summary["published_protocols"],
                         [dict(prompt_version=6, notes="full", wordlist_sha256=None)])
        self.invoke("make", ok=False)
        self.games.write_bytes(self.games.read_bytes() + b" ")
        self.invoke("verify", ok=False)

    def test_optional_fields_and_changed_totals(self):
        self.invoke("make", "--selection", "maybe", ok=False)
        self.invoke("make", "--commit", "abc", ok=False)
        self.invoke("make")
        record = json.loads(self.receipt.read_text())
        self.assertEqual(record["contributor_reported"], {})
        record["export"]["published_games"] = 9
        self.receipt.write_text(json.dumps(record))
        self.invoke("verify", ok=False)
