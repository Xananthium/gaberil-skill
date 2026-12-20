import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

KIT = Path(__file__).resolve().parents[1] / "dataset/gaberil-dataset-kit"


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class LocalPlayers(unittest.TestCase):
    def test_local_game(self):
        calls = []

        class Server(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append((self.path, self.headers.get("Authorization"), req))
                user = req["messages"][-1]["content"]
                text = "MESSAGE: hello\nMEANT: hello\nUNDERSTOOD: NONE"
                if user == "COUNTS ONLY":
                    text = json.dumps({"decision": "COUNTS ONLY", "conditions": []})
                elif "May we use your exchange" in user:
                    text = "COUNTS ONLY" if req["model"] == "small" else "YES"
                elif "How was that" in user:
                    text = "Fine"
                msg = dict(content="<think>private</think>" + text, reasoning="private")
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(dict(choices=[dict(message=msg, finish_reason="stop")])).encode())

        with tempfile.TemporaryDirectory() as tmp, HTTPServer(("127.0.0.1", 0), Server) as srv:
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            url = f"http://127.0.0.1:{srv.server_port}/v1"
            try:
                run = subprocess.run(["node", KIT / "run.mjs", "--local", "server",
                                      "--effort", "low", "--model-label", "Large Q4", "--model", "small", "--model-b", "large",
                                      "--run-by", "Test", "--out", tmp, "talk-everyday-3-english"],
                                     env=dict(os.environ, GABERIL_BASE_URL=url, GABERIL_TOKEN="test-key"),
                                     capture_output=True, text=True, timeout=30)
            finally:
                srv.shutdown()
                thread.join()
            self.assertEqual(run.returncode, 0, run.stderr)
            folder = Path(tmp) / "talk-everyday-3-english"
            record = json.loads((folder / "exchange.json").read_text())
            self.assertEqual(record["use"], "counts only")
            self.assertEqual(record["prompt_version"], "6-local-2")
            self.assertEqual(record["notes"], "pilot, local wording")
            config = json.loads((folder / "config.json").read_text())
            self.assertEqual(config["notes"], record["notes"])
            self.assertEqual(config["generation"]["request_timeout_ms"], 300000)
            self.assertEqual(config["prompt_version"], record["prompt_version"])
            self.assertEqual(record["requested_effort"], "low")
            self.assertEqual(record["operator_models"], {"A": "Large Q4", "B": None})
            self.assertEqual(record["turns"], 20)
            self.assertEqual(len(calls), 25)
            for path, auth, req in calls:
                self.assertEqual(req["reasoning_effort"], "low")
                self.assertEqual(path, "/v1/chat/completions")
                self.assertEqual(auth, "Bearer test-key")
            for _, _, req in calls[:-1]:
                note = req["messages"][0]["content"]
                self.assertIn("server chosen", note)
                self.assertIn("when each call starts and ends, how long it takes and the token counts", note)
                self.assertIn("just the line about your publication choice to a fresh copy of your model", note)
            self.assertEqual(calls[-2][2]["messages"][-2]["content"], "Fine")
            self.assertEqual(calls[-1][2]["model"], "small")
            self.assertEqual(len(calls[-1][2]["messages"]), 2)
            self.assertEqual(calls[-1][2]["messages"][-1]["content"], "COUNTS ONLY")
            results = json.loads((folder / "results.json").read_text())
            self.assertEqual(results["players"]["A"]["decision"], "COUNTS ONLY")
            self.assertEqual(results["players"]["A"]["method"], "inference-counts-v1")
            self.assertEqual(len(results["calls"]), 25)
            self.assertEqual(results["calls"][-1]["phase"], "classify")
            for file in folder.iterdir():
                for secret in ("test-key", url, "private"):
                    self.assertNotIn(secret, file.read_text())

    def test_no_fallback(self):
        for args in [[], ["--model", "big:cloud"], ["--model", "hf:someone/model"],
                     ["--model", "tiny", "--pilot", "pilot-mixed"]]:
            run = subprocess.run(["node", KIT / "run.mjs", "--local", "ollama",
                                  "--run-by", "Test", *args, "talk-everyday-3-english"],
                                 capture_output=True, text=True, timeout=10)
            self.assertNotEqual(run.returncode, 0)
            self.assertRegex(run.stderr, "requires|locally served")
