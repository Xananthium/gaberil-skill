import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[1] / "dataset/gaberil-dataset-kit"


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class VisibleAnswers(unittest.TestCase):
    def test_stream_and_limits(self):
        script = r"""
        import assert from "node:assert/strict";
        import { localPlayer } from "./local-players.mjs";
        const server = {url:"http://localhost/v1"};
        const counter = {count: text => text.split(/\s+/).length};
        let next, body;
        globalThis.fetch = async (_, req) => {
          body = JSON.parse(req.body);
          const bytes = new TextEncoder().encode(next);
          const split = bytes.indexOf(0xf0) + 2;
          return new Response(new ReadableStream({start(c) {
            c.enqueue(bytes.slice(0,split));
            c.enqueue(bytes.slice(split,split+3));
            c.enqueue(bytes.slice(split+3));
            c.close();
          }}));
        };
        const event = value => "data: "+JSON.stringify(value)+"\r\n\r\n";
        const delta = (delta, finish_reason = null) => event({choices:[{delta,finish_reason}]});
        const usage = event({choices:[],usage:{completion_tokens:8701,prompt_tokens:32,unknown:"never keep"}});
        const end = delta({},"stop") + usage + "data: [DONE]\n\n";
        const hidden = delta({reasoning_content:"thinking ".repeat(4700)});
        const ask = async (stream,metrics={},effort="high") => {
          next = stream;
          return localPlayer(server,"one",effort,counter)({system:"question",user:"answer"},metrics);
        };
        const valid = hidden + delta({content:"🐾 rep"}) + delta({content:"ly "+"word ".repeat(3998)});
        const metrics = {};
        assert.equal((await ask(valid+end,metrics)).split(" ").length,4000);
        assert.equal(body.stream,true);
        assert.equal(body.reasoning_effort,"high");
        for (const key of ["max_tokens","max_completion_tokens","reasoning_budget_tokens"])
          assert(!(key in body));
        assert.equal(metrics.visible_tokens,4000);
        assert.equal(metrics.completion_tokens,8701);
        assert.equal(metrics.reasoning_tokens,null);
        assert(!JSON.stringify(metrics).includes("never keep"));
        await assert.rejects(ask(valid+delta({content:"one"})+end),/4000/);
        await assert.rejects(ask(delta({content:"YES"}) + delta({},"length")+end),/Incomplete/);
        await assert.rejects(ask(delta({content:"YES"})+delta({},"stop")),/Incomplete/);
        await assert.rejects(ask(delta({content:"<thi"})+delta({content:"nk>"} )+end),/separate reasoning/);
        await assert.rejects(ask("data: bad\n\n"),/Invalid/);
        await assert.rejects(ask(event({error:{message:"hidden"}})+end),/Unexpected/);
        assert.deepEqual(await ask(delta({},"content_filter")+end),{refused:true});
        assert.deepEqual(await ask(delta({refusal:"cannot"})+end),{refused:true});
        await ask(delta({content:"YES"})+end,{},"");
        assert(!("reasoning_effort" in body));
        """
        subprocess.run(["node", "--input-type=module", "-e", script], cwd=KIT, check=True, timeout=15)

    @unittest.skipUnless((KIT / "node_modules/@huggingface/tokenizers").is_dir(), "npm install for tokenizer")
    def test_tokenizer_is_local_and_recorded_without_its_path(self):
        script = r"""
        import { main } from "./run.mjs";
        import assert from "node:assert/strict";
        import { readFileSync } from "node:fs";
        import { createHash } from "node:crypto";
        const folder = process.argv[1], id = "talk-everyday-3-english";
        const args = ["--local","ollama","--model","test","--run-by","Test","--tokenizer",folder,"--out",folder,id];
        await assert.rejects(main([...args,"--model-b","two"]),/tokenizer-b/);
        globalThis.fetch = async (_, req) => {
          const body = JSON.parse(req.body);
          assert.equal(body.stream,true);
          assert(!("max_tokens" in body || "reasoning_effort" in body));
          const user = body.messages.at(-1).content;
          const content = user.includes("May we use") ? "YES" : user.includes("How was")
            ? "Fine" : "MESSAGE: go\nDONE:";
          const event = JSON.stringify({choices:[{delta:{content},finish_reason:"stop"}]});
          return new Response("data: "+event+"\n\ndata: [DONE]\n\n");
        };
        await main(args);
        const get = file => JSON.parse(readFileSync(folder+"/"+id+"/"+file));
        const config = get("config.json"), results = get("results.json");
        assert.equal(config.generation.visible_only_limit,4000);
        assert.equal(config.generation.max_tokens,null);
        assert.equal(config.generation.request_timeout_ms,900000);
        assert(!JSON.stringify(config).includes(folder));
        for (const name of ["tokenizer.json","tokenizer_config.json"])
          assert.equal(config.generation.tokenizer_sha256.A[name],
            createHash("sha256").update(readFileSync(folder+"/"+name)).digest("hex"));
        assert.deepEqual(results.calls.map(c=>c.visible_tokens),[3,3,1,1,1,1]);
        """
        with tempfile.TemporaryDirectory() as tmp:
            files = {"model": {"type": "WordLevel", "vocab": {"[UNK]": 0}, "unk_token": "[UNK]"},
                     "pre_tokenizer": {"type": "WhitespaceSplit"}, "decoder": None,
                     "normalizer": None, "post_processor": None, "added_tokens": []}
            (Path(tmp) / "tokenizer.json").write_text(json.dumps(files))
            (Path(tmp) / "tokenizer_config.json").write_text("{}")
            subprocess.run(["node", "--input-type=module", "-e", script, tmp], cwd=KIT, check=True, timeout=15)
