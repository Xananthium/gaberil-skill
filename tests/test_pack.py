import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

PACK = Path(__file__).resolve().parents[1] / "dataset/gaberil-dataset-kit/pack.mjs"


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class Packing(unittest.TestCase):
    def test_sharing_can_only_get_more_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, use, answer in [
                ("both", "publish", "YES"), ("one", "publish", "COUNTS ONLY"),
                ("limited", "counts only", "YES"), ("no", "counts only", "NO"),
                ("missing", "counts only", None), ("blank", "publish", "UNCLEAR"),
                ("excluded", "leave out", "YES"), ("ambiguous", "publish", "YES")]:
                folder = root / "runs" / name
                folder.mkdir(parents=True)
                record = dict(exchange=name, use=use, run_by="Private",
                              tools={"A": {"extra_flags": ["private flag"]}},
                              after={"A": {"publish": "YES", "debrief": "YES"},
                                     "B": {"publish": answer, "debrief":
                                           "Yes, but do not publish" if name == "ambiguous" else answer}})
                (folder / "exchange.json").write_text(json.dumps(record))
                (folder / "turns.jsonl").write_text('{"message":"private words"}')
            for flags in ([], ["--counts-only"]):
                result = subprocess.run(["node", PACK, *flags, "Credit"], cwd=root,
                                        capture_output=True, text=True, timeout=10, check=True)
                file = root / ("gaberil-games-credit-counts.json" if flags else
                               "gaberil-games-credit.json")
                data = file.read_bytes()
                self.assertIn(hashlib.sha256(data).hexdigest(), result.stdout)
                self.assertNotIn(b"private flag", data)
                out = json.loads(data)
                self.assertEqual(out["left_out"], 5)
                self.assertEqual([e["exchange"] for e in out["publish"]],
                                 [] if flags else ["both"])
                self.assertCountEqual([e["exchange"] for e in out["counts_only"]],
                                      ["one", "limited"] + (["both"] if flags else []))
                if flags:
                    self.assertNotIn(b"private", data.lower())
