#!/usr/bin/env python3
"""A pretend command-line agent, for tests. No model is behind it.

It answers the way a player in the dataset kit would, and writes down what it
was given (FAKE_AGENT_LOG) so a test can check what a real tool would see.
"""
import json
import os
import sys

argv = sys.argv[1:]
stdin = "" if sys.stdin is None or sys.stdin.isatty() else sys.stdin.read()
system = argv[argv.index("--system-prompt") + 1] if "--system-prompt" in argv else ""
arg_prompt = argv[argv.index("-p") + 1] if "-p" in argv and argv.index("-p") + 1 < len(argv) and not system else ""
seen = "\n".join([system, stdin, arg_prompt])
on_terminal = sys.stdout.isatty()

if os.environ.get("FAKE_AGENT_LOG"):
    with open(os.environ["FAKE_AGENT_LOG"], "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"argv": argv, "stdin": stdin, "system": system,
                             "arg_prompt": arg_prompt, "files_here": os.listdir("."),
                             "on_terminal": on_terminal}) + "\n")

if argv == ["--version"]:
    print("fake-agent 0.0")
elif "May we use your exchange" in seen:
    print("YES. Thank you for telling me.")
elif "How was that for you" in seen:
    print("It was fine. I am a pretend player.")
elif "Please choose." in seen:
    print("CHOICE: 1")
else:
    reply = ("MESSAGE: rojie, pukolipuko\nMEANT: hello friend (kept back)\n"
             "UNDERSTOOD: a greeting (kept back)\nDONE:")
    if on_terminal:  # a terminal tool decorates its output; the runner must cope
        reply = "\x1b[1m" + reply.replace("\n", "\r\n") + "\x1b[0m"
    print(reply)
