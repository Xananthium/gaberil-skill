#!/usr/bin/env python3
"""Run a command with a pseudo-terminal as its output and print what it said.

    python3 pty_run.py <seconds> <command> [args...]

Some command-line agents (agy, in some versions) print nothing in their
one-shot mode unless their output is a terminal. Node has no pseudo-terminal
of its own, so cli-players.mjs calls this. Standard library only.
"""
import os
import pty
import select
import subprocess
import sys
import time


def main(argv):
    timeout = float(argv[0])
    cmd = argv[1:]
    master, slave = pty.openpty()
    try:
        proc = subprocess.Popen(cmd, stdout=slave, stderr=slave,
                                stdin=subprocess.DEVNULL)
    finally:
        os.close(slave)
    deadline = time.monotonic() + timeout
    out = sys.stdout.buffer
    try:
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                proc.kill()
                sys.stderr.write("timed out\n")
                return 124
            ready, _, _ = select.select([master], [], [], min(left, 0.5))
            if ready:
                try:
                    data = os.read(master, 65536)
                except OSError:
                    data = b""
                if not data:
                    break
                out.write(data)
            elif proc.poll() is not None:
                break
    finally:
        os.close(master)
    out.flush()
    return proc.wait()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
