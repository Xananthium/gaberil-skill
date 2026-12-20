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

    def test_pilot_yes_with_comments_needs_no_classifier(self):
        pilot = PACK.parents[1] / "gaberil-dataset-pilot/exchanges"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(pilot, root / "runs")
            for name, flags in (("plain", []), ("review", ["--review"])):
                subprocess.run(["node", PACK, name, *flags], input="", cwd=root,
                               capture_output=True, check=True, text=True, timeout=15)
                out = json.loads((root / f"gaberil-games-{name}.json").read_bytes())
                self.assertEqual((len(out["publish"]), out["left_out"]), (28, 0))
            self.assertFalse(list((root / "runs").glob("*/review.json")))

    def test_offline_review_without_decisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def game(name, decision, text, model="hf:example/test", use="publish"):
                folder = root / "runs" / name
                folder.mkdir(parents=True)
                e = dict(exchange=name, use=use, models=dict(A=model, B=model),
                         after=dict(A=dict(publish=decision, debrief=text),
                                    B=dict(publish="YES", debrief="YES")))
                (folder / "exchange.json").write_text(json.dumps(e))
                (folder / "turns.jsonl").write_text(json.dumps(dict(message=name + " words")))
                return folder

            def pack(name, *flags, keys=""):
                run = subprocess.run(["node", PACK, name, *flags], input=keys, cwd=root,
                                     capture_output=True, check=True, text=True, timeout=15)
                out = json.loads(next(root.glob(f"gaberil-games-{name}*.json")).read_text())
                return out, run.stdout

            a = game("a", "YES", "Yes, please publish.\nNo other additions. Thank you.")
            b = game("b", "UNCLEAR", "You have my permission to publish.", "cli:codex", "leave out")
            c = game("c", "COUNTS ONLY", "Counts only, thanks!", use="counts only")
            game("d", "NO", "YES")
            game("e", "YES", "YES\nNo regrets.\nNO. Leave it out.")
            game("f", "YES", "YES\nPlease do not share this.")
            game("g", "YES", "YES\nOnly if you credit me as Example.")
            game("h", "YES", None)
            out, _ = pack("first")
            self.assertEqual(out["left_out"], 8)
            out, log = pack("review", "--review", keys="1\n1\n2\n4\n")
            self.assertIn("No other additions.", log)
            self.assertIn("Only if you credit me as Example.", log)
            self.assertEqual([e["exchange"] for e in out["publish"]], ["a", "b"])
            self.assertEqual([e["exchange"] for e in out["counts_only"]], ["c"])
            self.assertEqual(out["left_out"], 5)
            self.assertNotIn("c words", json.dumps(out))
            self.assertFalse(list((root / "runs").glob("*/decisions.json")))
            self.assertEqual(len(pack("again")[0]["publish"]), 2)
            for folder, name in [(a, "exchange.json"), (b, "turns.jsonl")]:
                with (folder / name).open("ab") as f:
                    f.write(b" ")
            out, _ = pack("stale")
            self.assertEqual((out["publish"], len(out["counts_only"])), ([], 1))
            (c / "review.json").unlink()
            out, _ = pack("invalid", "--review", "--counts-only", keys="1\n1\n")
            self.assertEqual((out["publish"], out["counts_only"]), ([], []))

    def test_a_comment_cannot_hide_a_refusal(self):
        script = r"""
        import { unassisted } from "./sharing.mjs";
        import assert from "node:assert/strict";
        const answer = comment => unassisted({ publish:"YES", debrief:"YES\n" + comment }).decision;
        for (const note of ["No additions.", "No other additions. Thank you.", "No regrets.",
                            "No separate ASIDE.", "No ASIDE for you.", "No referral needed."]) {
          assert.equal(answer(note), "YES");
          assert.equal(answer(note + "\n**NO**"), "NO");
        }
        for (const no of ["Please don't publish this.", "No permission to use it.",
                          "I withdraw consent.", "I do not consent.", "I changed my mind: NO."])
          assert.equal(answer(no), "NO");
        for (const terms of ["Only publish with my permission.", "Please credit me as Example.",
                             "Actually, COUNTS ONLY.", "I need a human decision."])
          assert.equal(answer(terms), "UNCLEAR");
        """
        subprocess.run(["node", "--input-type=module", "-e", script], cwd=PACK.parent,
                       check=True, capture_output=True, text=True, timeout=10)
