"""Check when records are made and what may leave the machine."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile

KIT = Path(__file__).resolve().parents[1] / "dataset/gaberil-dataset-kit"
NODE = shutil.which("node")
GAME = "talk-everyday-3-english"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


# Look at the files from *inside* the transport, including between the two debriefs.
PLAY = r"""
import { main } from "./run.mjs";
import { readFileSync, existsSync } from "node:fs";
import assert from "node:assert/strict";
const [out, kind, id] = process.argv.slice(1);
const folder = out + "/" + id;
const get = name => JSON.parse(readFileSync(folder + "/" + name));
const options = ["--local","ollama","--run-by","Tester","--model","one","--model-b","two",
  "--effort","high","--server-default","medium","--out",out,id];
const answers = {
  yes: "YES", no: "NO", counts: "COUNTS ONLY", wrong: "COUNTS ONLY",
  conditional: "YES. Publish it under Claude (Anthropic).\nPersonal note",
  unclear: "Maybe.", fail: "YES", unverified: "COUNTS ONLY",
};
let n = 0;
globalThis.fetch = async (_, req) => {
  const body = JSON.parse(req.body), user = body.messages.at(-1).content;
  const config = get("config.json"), results = get("results.json");
  assert.equal(results.status, "running");
  assert.equal(results.calls.length,n++);
  assert.equal(results.run_id,config.run_id);
  assert.equal(config.effort.requested,"high");
  assert.equal(config.effort.operator_reported_default,"medium");
  assert.equal(config.effort.verified_effective,null);
  assert.equal(body.max_tokens,4000);
  assert.equal(body.reasoning_effort,"high");
  assert(!existsSync(folder+"/exchange.json"));
  if (kind === "fail" && n === 2) return new Response("secret error",{status:503});
  let content = "MESSAGE: words-" + kind + "\nMEANT: note\nDONE:";
  if (body.messages[0].content.startsWith("Classify")) {
    assert.equal(body.model,"one");
    assert.equal(body.messages.length,2);
    assert.equal(user,answers[kind].split("\n")[0]);
    assert.equal(results.players.B.recorded_answer,"YES");
    if (kind === "unverified") return new Response("secret error",{status:503});
    const decision = {counts:"COUNTS ONLY", wrong:"YES", conditional:"YES_WITH_CONDITIONS"}[kind] ?? "UNCLEAR";
    content = JSON.stringify({decision,conditions:kind==="conditional"?["Publish it under Claude (Anthropic)."]:[]});
  } else if (user.includes("How was that")) {
    if (body.model === "two") assert.equal(results.players.A.recorded_answer,answers[kind]);
    content = "reflection-" + kind;
  } else if (user.includes("May we use")) content = body.model === "one" ? answers[kind] : "YES";
  return Response.json({choices:[{message:{content, reasoning_content:"secret thinking"},finish_reason:"stop"}],
    usage:{prompt_tokens:23, completion_tokens:42,completion_tokens_details:{reasoning_tokens:17}, debug:"secret field"}});
};
await main(options);
"""


@unittest.skipUnless(NODE, "Node is not installed")
class RuntimeEvidence(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def game(self, kind, success=True):
        folder = self.root / kind
        result = subprocess.run([NODE, "--input-type=module", "-e", PLAY, folder, kind, GAME], cwd=KIT,
                                text=True, capture_output=True, timeout=15)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return folder / GAME, result.stderr

    def pack(self, name, *args, answer=""):
        cmd = [NODE, KIT / "pack.mjs", name, *args]
        return subprocess.run(cmd, cwd=self.root, capture_output=True, text=True,
                              input=answer, timeout=15, check=True)

    def test_originals_and_failure(self):
        for kind in ("conditional", "fail"):
            d, stderr = self.game(kind, kind != "fail")
            r = read(d / "results.json")
            self.assertEqual(r["config_sha256"], sha((d / "config.json").read_bytes()))
            self.assertEqual(r["conversation_sha256"], sha((d / "turns.jsonl").read_bytes()))
            self.assertEqual(r["calls"][0]["reasoning_tokens"], 17)
            for line in (d / "SHA256SUMS").read_text().splitlines():
                checksum, name = line.split("  ")
                self.assertEqual(sha((d / name).read_bytes()), checksum)
            for p in d.iterdir():
                self.assertNotIn(b"secret", p.read_bytes())
            if kind == "fail":
                self.assertIn("503", stderr)
                self.assertEqual(r["status"], "failed")
                self.assertEqual(r["calls"][-1]["http_status"], 503)
                self.assertFalse((d / "exchange.json").exists())
                self.assertIn("fresh --out", self.game("fail", False)[1])
                self.assertEqual(r, read(d / "results.json"))
            else:
                self.assertEqual(r["status"], "complete")
                self.assertEqual(r["players"]["A"]["conditions"], ["Publish it under Claude (Anthropic)."])
                self.assertEqual(r["players"]["A"]["recorded_answer"], read(d / "exchange.json")["after"]["A"]["debrief"])
                self.assertEqual(r["players"]["A"]["model"], "one")
                self.assertEqual(r["calls"][-1]["phase"], "classify")

    def test_continue_after_interruption(self):
        first, *rest = read(KIT / "pilot/manifest.json")["run_in_this_order"]
        interrupted = self.root / first
        interrupted.mkdir()
        (interrupted / "turns.jsonl").write_bytes(b"unfinished")
        run = subprocess.run([NODE, KIT / "run.mjs", "--fake", "--all", "--out", self.root],
                             capture_output=True, text=True, check=True, timeout=15)
        self.assertIn(f"Skipped {first}: unfinished game", run.stderr)
        self.assertEqual(list(interrupted.iterdir()), [interrupted / "turns.jsonl"])
        self.assertEqual((interrupted / "turns.jsonl").read_bytes(), b"unfinished")
        for game in rest:
            record = read(self.root / game / "exchange.json")
            self.assertEqual(record["notes"], "pilot")
            self.assertEqual(record["prompt_version"], 6)

    def test_missing_or_changed_record_cannot_fall_back(self):
        d, _ = self.game("yes")
        for i, name in enumerate(["turns.jsonl", "decisions.json", "config.json", "results.json",
                                  "exchange.json", "SHA256SUMS"]):
            path = d / name
            data = path.read_bytes()
            if name in ("results.json", "decisions.json"):
                path.unlink()
            else:
                path.write_bytes(data + b" ")
            self.pack(str(i), "yes")
            out = read(self.root / f"gaberil-games-{i}.json")
            self.assertEqual((out["left_out"], out["publish"], out["counts_only"]), (1, [], []))
            path.write_bytes(data)

    def test_decision_cannot_expand_sharing(self):
        kinds = ["no", "wrong", "unclear", "unverified", "conditional", "counts", "yes"]
        for kind in kinds:
            self.game(kind)
        self.pack("test", *kinds)
        out = read(self.root / "gaberil-games-test.json")
        self.assertEqual(out["left_out"], 5)
        self.assertEqual(len(out["counts_only"]), 1)
        self.assertEqual(len(out["publish"]), 1)
        for kind in kinds[:-1]:
            self.assertNotIn("words-" + kind, json.dumps(out))
        self.assertNotIn("Claude", json.dumps(out))

    @unittest.skipUnless((KIT / "node_modules/fflate").is_dir(), "npm install for ZIP support")
    def test_evidence_zip_is_selected_by_both_players_and_contributor(self):
        kinds = ["conditional", "counts", "no", "unverified", "yes"]
        for kind in kinds:
            d, _ = self.game(kind)
            (d / "never-send.txt").write_text("secret")
        self.pack("review", "conditional", "--review", answer="1\n")
        for flags, suffix, full, counts in [([], "", 2, 1), (["--counts-only"], "-counts", 0, 3)]:
            result = self.pack("zip", *kinds, "--evidence", *flags)
            path = self.root / f"gaberil-games-zip{suffix}-evidence.zip"
            self.assertIn(sha(path.read_bytes()), result.stdout)
            with zipfile.ZipFile(path) as z:
                self.assertCountEqual(z.namelist(), ["games.json", "config.json", "results.json", "SHA256SUMS"])
                data = b"".join(z.read(n) for n in z.namelist())
                for line in z.read("SHA256SUMS").decode().splitlines():
                    checksum, name = line.split("  ")
                    self.assertEqual(sha(z.read(name)), checksum)
                batch, conf, results = [json.loads(z.read(f + ".json")) for f in ("games", "config", "results")]
                self.assertEqual(results["games_sha256"], sha(z.read("games.json")))
                self.assertEqual(results["config_sha256"], sha(z.read("config.json")))
                self.assertEqual(len(batch["publish"]), full)
                self.assertEqual(len(batch["counts_only"]), counts)
                self.assertEqual(len(conf["publish"]), full)
                self.assertEqual(len(results["publish"]), full)
                for i, g in enumerate(batch["publish"]):
                    turns = "".join(json.dumps(t, separators=(",", ":")) + "\n" for t in g["turns"])
                    self.assertEqual(results["publish"][i]["conversation_sha256"], sha(turns.encode()))
                    self.assertEqual(results["publish"][i]["run_id"], conf["publish"][i]["run_id"])
                self.assertNotIn(b"secret", data)
                for kind in (kinds if flags else ["counts", "no", "unverified"]):
                    self.assertNotIn(("words-" + kind).encode(), data)
                    self.assertNotIn(("reflection-" + kind).encode(), data)
                    self.assertNotIn(sha((self.root / kind / GAME / "turns.jsonl").read_bytes()).encode(), data)
                if flags:
                    for term in (b"Claude", b"recorded_answer", b"conditions", b"conversation_sha256", b"Tester"):
                        self.assertNotIn(term, data)
                else:
                    self.assertIn(b"Publish it under Claude (Anthropic).", data)
                    self.assertTrue(results["release"][0]["reviewed_at"])
                    self.assertIsNone(results["release"][1]["reviewed_at"])
                target = self.root / ("extracted" + suffix)
                z.extractall(target)
                verify = [NODE, KIT / "verify.mjs", target]
                subprocess.run(verify, check=True, capture_output=True, timeout=10)
                if full:
                    # Recompute the transfer checks after editing one turn. The runtime SHA must still fail.
                    batch["publish"][0]["turns"][0]["message"] = "replacement"
                    (target / "games.json").write_text(json.dumps(batch))
                    results["games_sha256"] = sha((target / "games.json").read_bytes())
                    (target / "results.json").write_text(json.dumps(results))
                    (target / "SHA256SUMS").write_text("".join(
                        sha((target / name).read_bytes()) + "  " + name + "\n"
                        for name in ["games.json", "config.json", "results.json"]))
                    bad = subprocess.run(verify, capture_output=True, text=True, timeout=10)
                    self.assertNotEqual(bad.returncode, 0)
                    self.assertIn("Runtime record", bad.stderr)

    def test_hosted_review_keeps_the_answer_and_the_original_record(self):
        script = r"""
        import { main } from "./run.mjs";
        import assert from "node:assert/strict";
        const [out, game] = process.argv.slice(1);
        process.env.HF_INFERENCE_TOKEN = "fake";
        let calls = 0;
        globalThis.fetch = async (_, req) => {
          const {messages} = JSON.parse(req.body);
          assert(!messages[0].content.startsWith("Classify"));
          const prompt = messages.at(-1).content;
          const content = prompt.includes("May we use") ? "Yes, please publish.\nNo other additions. Thank you."
            : prompt.includes("How was that") ? "Fine" : "MESSAGE: hi\nDONE:";
          calls++;
          return Response.json({choices:[{message:{content}, finish_reason:"stop"}],usage:{cost:0}});
        };
        await main(["--model","hf:maker/test","--run-by","Tester","--out",out,"--spent",out+"/spent",game]);
        assert.equal(calls,6);
        """
        games_dir = self.root / "hosted"
        subprocess.run([NODE, "--input-type=module", "-e", script, games_dir, GAME], cwd=KIT,
                       capture_output=True, check=True, text=True, timeout=15)
        folder = games_dir / GAME
        original = (folder / "results.json").read_bytes()
        self.pack("waiting", "hosted")
        self.assertEqual(read(self.root / "gaberil-games-waiting.json")["left_out"], 1)
        answer = self.pack("accepted", "hosted", "--review", answer="1\n")
        self.assertIn("No other additions.", answer.stdout)
        full, = read(self.root / "gaberil-games-accepted.json")["publish"]
        self.assertEqual(full["after"], read(folder / "exchange.json")["after"])
        self.assertEqual((folder / "results.json").read_bytes(), original)
        self.assertFalse((folder / "decisions.json").exists())
        self.assertEqual(read(folder / "review.json")["choice"], "publish")
        if (KIT / "node_modules/fflate").is_dir():
            self.pack("confirmed", "hosted", "--evidence")
            with zipfile.ZipFile(self.root / "gaberil-games-confirmed-evidence.zip") as z:
                self.assertEqual(json.loads(z.read("games.json"))["publish"], [full])
                self.assertTrue(json.loads(z.read("results.json"))["release"][0]["reviewed_at"])
                z.extractall(self.root / "checked")
            subprocess.run([NODE, KIT / "verify.mjs", "checked"], cwd=self.root,
                           capture_output=True, check=True, timeout=10)
