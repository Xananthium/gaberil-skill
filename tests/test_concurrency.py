from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[1] / "dataset/gaberil-dataset-kit"


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class ConcurrentGames(unittest.TestCase):
    def test_local_groups(self):
        script = """
        import { main } from "./run.mjs";
        import assert from "node:assert/strict";
        import { readFileSync, readdirSync } from "node:fs";
        let active = 0, peak = 0, stop = false, fail = false;
        globalThis.fetch = async (_, request) => {
          peak = Math.max(peak, ++active);
          await new Promise(resolve => setTimeout(resolve, 5));
          active--;
          if (fail) { fail = false; return {ok: false, status: 503}; }
          const user = JSON.parse(request.body).messages.at(-1).content;
          const content = user.includes("May we use") ? "NO" : user.includes("How was that")
            ? "Fine" : stop ? "ASIDE: stop" : "MESSAGE: hi\\nMEANT: hi\\nUNDERSTOOD: NONE\\nDONE:";
          return Response.json({choices: [{finish_reason: "stop", message: {content}}]});
        };
        const ids = [1,2,3,4].map(n => "talk-everyday-" + n + "-english");
        const args = ["--local","ollama","--model","test","--run-by","Test"];
        const out = process.argv[1];
        for (const bad of ["0", "-1", "1.5", "abc"])
          await assert.rejects(main([...args, "--concurrency",bad,ids[0]]), /positive integer/);
        await assert.rejects(main(["--fake","--concurrency","2",ids[0]]), /requires --local/);
        await main([...args,"--out",out+"/serial",...ids.slice(0,2)]);
        assert.equal(peak,1);
        args.push("--concurrency","2");
        await main([...args,"--out",out+"/pair",ids[0],...ids]);
        assert.equal(peak,2);
        const runs = new Set();
        for (const id of ids) {
          const folder = out+"/pair/"+id;
          const record = JSON.parse(readFileSync(folder+"/exchange.json"));
          assert.equal(record.concurrency,2);
          const config = JSON.parse(readFileSync(folder+"/config.json"));
          const result = JSON.parse(readFileSync(folder+"/results.json"));
          assert.equal(config.exchange,id);
          assert.equal(config.run_id,result.run_id);
          assert.deepEqual(result.calls.map(c=>c.player),["A","B","A","A","B","B"]);
          runs.add(result.run_id);
          const turns = readFileSync(folder+"/turns.jsonl","utf8").trim().split("\\n").map(s=>JSON.parse(s));
          assert.deepEqual(turns.map(t=>[t.exchange,t.player]),[[id,"A"],[id,"B"]]);
        }
        assert.equal(runs.size,4);
        fail = true;
        await assert.rejects(main([...args,"--out",out+"/error",...ids]), /503/);
        assert.equal(active,0);
        assert.equal(readdirSync(out+"/error").length,2);
        stop = true;
        await main([...args,"--out",out+"/pause",...ids,"talk-everyday-1-gaberil"]);
        assert.equal(process.exitCode,4);
        assert.equal(readdirSync(out+"/pause").length,4);
        process.exitCode = 0;
        """
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(["node", "--input-type=module", "-e", script, tmp],
                                    cwd=KIT, text=True, capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
