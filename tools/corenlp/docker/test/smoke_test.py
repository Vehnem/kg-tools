#!/usr/bin/env python3
"""Smoke test of the CoreNLP image (OpenIE). Needs Docker and Python 3 only."""

import argparse
import json
import subprocess
import sys

# Runs inside the container, so no root-owned files are left on the host.
OPENIE = r"""
set -e
echo "Barack Obama was born in Hawaii." > /tmp/a.txt
bash openie.sh /tmp/a.txt /tmp/out >&2
cat /tmp/out/a.txt.json
"""


def docker(image, *command):
    return subprocess.run(
        ["docker", "run", "--rm", "--pull", "never", "--network", "none", image] + list(command),
        capture_output=True, text=True, timeout=900)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="kgt/corenlp:latest")
    image = parser.parse_args().image
    failures = 0

    done = docker(image, "bash", "-c", OPENIE)
    triples = set()
    if done.returncode == 0:
        for sentence in json.loads(done.stdout)["sentences"]:
            triples.update((t["subject"], t["relation"], t["object"]) for t in sentence["openie"])
    ok = ("Barack Obama", "was born in", "Hawaii") in triples
    print("{}  OpenIE extracts the known triple".format("ok  " if ok else "FAIL"))
    if not ok:
        failures += 1
        print("exit {} triples {}\n{}".format(done.returncode, triples, done.stderr[-3000:]))

    done = docker(image, "bash", "openie.sh", "/tmp/absent.txt", "/tmp/out")
    # Exit 1 is the tool failing; 125-127 would mean it never ran.
    ok = done.returncode == 1
    print("{}  missing input fails".format("ok  " if ok else "FAIL"))
    failures += not ok

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
