import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[1] / "dataset/gaberil-dataset-kit"


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class Decisions(unittest.TestCase):
    def test_classifier(self):
        script = """
        import assert from "node:assert/strict";
        import { classify } from "./decisions.mjs";
        let calls = 0;
        const player = async req => {
          calls++;
          assert.deepEqual(Object.keys(req).sort(), ["system","user"]);
          assert.equal(req.user, "Yes, if credited.");
          return JSON.stringify({decision:"YES_WITH_CONDITIONS",conditions:["if credited"]});
        };
        for (const [text, value] of [["**YES**","YES"],["No.","NO"],["","UNCLEAR"]])
          assert.equal((await classify(text,player)).decision,value);
        const original = "YES: publish it, with your English notes and your answers, under the name of your model.";
        assert.equal((await classify(original,player)).decision,"YES");
        const later = await classify(original+"\\nPublish it under Claude (Anthropic).",player);
        assert.equal(later.decision,"YES_WITH_CONDITIONS");
        assert.deepEqual(later.conditions,["Publish it under Claude (Anthropic)."]);
        assert.equal(calls,0);
        const c = await classify("Yes, if credited.\\nPrivate note",player);
        assert.equal(calls,1);
        assert.equal(c.decision,"YES_WITH_CONDITIONS");
        assert.deepEqual(c.conditions,["if credited"]);
        const counts = await classify("**COUNTS ONLY**\\nPrivate note", async req => {
          calls++;
          assert.equal(req.user, "**COUNTS ONLY**");
          assert.deepEqual(Object.keys(req).sort(), ["system","user"]);
          return JSON.stringify({decision:"COUNTS ONLY",conditions:[]});
        });
        assert.equal(calls,2);
        assert.equal(counts.decision,"COUNTS ONLY");
        assert.equal(counts.method,"inference-counts-v1");
        for (const text of ["counts only","COUNTS ONLY. Thank you."]) {
          const result = await classify(text, async () => '{"decision":"YES","conditions":[]}');
          assert.equal(result.decision,"UNCLEAR");
          assert.equal(result.failed,true);
        }
        const extra = await classify("YES.\\nPublish it under Claude (Anthropic).", player);
        assert.equal(calls,2);
        assert.equal(extra.decision,"YES_WITH_CONDITIONS");
        assert.deepEqual(extra.conditions,["Publish it under Claude (Anthropic)."]);
        for (const reply of ["bad", '{"decision":"YES_WITH_CONDITIONS","conditions":["invented"]}',
                             '{"decision":"YES","conditions":["if credited"]}'])
          assert.equal((await classify("Yes, if credited.",async()=>reply)).decision,"UNCLEAR");
        """
        subprocess.run(["node", "--input-type=module", "-e", script], cwd=KIT, check=True, timeout=10)

    def test_packing(self):
        prompt = subprocess.check_output(["node", "--input-type=module", "-e",
            'import {prompt} from "./decisions.mjs"; process.stdout.write(prompt)'], cwd=KIT, text=True)
        for decision, key, full, counts in [
                ("YES_WITH_CONDITIONS", None, 0, 0), ("YES_WITH_CONDITIONS", "1", 1, 0),
                ("YES_WITH_CONDITIONS", "2", 0, 1), ("YES_WITH_CONDITIONS", "3", 0, 0),
                ("YES_WITH_CONDITIONS", "4", 0, 0), ("NO", "1", 0, 0),
                ("COUNTS ONLY", "1", 0, 0), ("UNCLEAR", "1", 0, 0)]:
            with self.subTest(decision=decision, key=key), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp) / "runs/game"
                folder.mkdir(parents=True)
                record = dict(exchange="game", models=dict(A="one", B="two"), use="publish",
                              after=dict(A=dict(publish="YES", debrief="Yes, if credited."),
                                         B=dict(publish="YES", debrief="YES")))
                data = json.dumps(record).encode()
                (folder / "exchange.json").write_bytes(data)
                (folder / "turns.jsonl").write_text('{"message":"private"}')
                report = dict(exchange_sha256=hashlib.sha256(data).hexdigest(), prompt=prompt,
                              players=dict(A=dict(model="one", decision=decision,
                                  conditions=["if credited"] if decision == "YES_WITH_CONDITIONS" else []),
                                  B=dict(model="two", decision="YES", conditions=[])))
                (folder / "decisions.json").write_text(json.dumps(report))

                def pack(name, choice=None):
                    args = ["--review"] if choice else []
                    subprocess.run(["node", KIT / "pack.mjs", *args, name], cwd=tmp,
                                   input=(choice or "") + "\n", text=True, capture_output=True,
                                   check=True, timeout=10)
                    return json.loads((Path(tmp) / f"gaberil-games-{name}.json").read_text())

                out = pack("first", key)
                self.assertEqual((len(out["publish"]), len(out["counts_only"])), (full, counts))
                if full:
                    self.assertEqual(out["publish"][0]["reviewed_decisions"]["A"]["conditions"], ["if credited"])
                    self.assertEqual(len(pack("again")["publish"]), 1)
                    (folder / "exchange.json").write_bytes(data + b" ")
                    self.assertFalse(pack("stale")["publish"])
                else:
                    self.assertNotIn("if credited", json.dumps(out))
