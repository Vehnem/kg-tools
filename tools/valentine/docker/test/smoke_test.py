#!/usr/bin/env python3
"""Smoke test of the Valentine image. Needs Docker and Python 3 only."""

import argparse
import json
import subprocess
import sys

# Runs inside the container, so no root-owned files are left on the host.
TABLES = r"""
set -e
mkdir -p /tmp/a /tmp/b
printf 'author,city\nAda Lovelace,London\nAlan Turing,Wilmslow\n' > /tmp/a/x.csv
printf 'writer,town\nAda Lovelace,London\nAlan Turing,Wilmslow\n' > /tmp/b/y.csv
"""
FILES = TABLES + "bash valentine.sh /tmp/a/x.csv /tmp/b/y.csv /tmp/out.json >&2\ncat /tmp/out.json\n"
DIRECTORIES = TABLES + "bash valentine_v2.sh /tmp/a /tmp/b /tmp/out.json 500 >&2\ncat /tmp/out.json\n"


def docker(image, *command):
    return subprocess.run(
        ["docker", "run", "--rm", "--pull", "never", "--network", "none", image] + list(command),
        capture_output=True, text=True, timeout=600)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="kgt/valentine:latest")
    image = parser.parse_args().image
    failures = 0
    expected = {("author", "writer"), ("city", "town")}

    for name, script in (("file matching (v1)", FILES), ("directory matching (v2)", DIRECTORIES)):
        done = docker(image, "bash", "-c", script)
        found = None
        if done.returncode == 0:
            found = {(m["id_1"], m["id_2"]) for m in json.loads(done.stdout)["matches"]}
        ok = found == expected
        print("{}  {}".format("ok  " if ok else "FAIL", name))
        if not ok:
            failures += 1
            print("exit {} found {}\n{}".format(done.returncode, found, done.stderr[-3000:]))

    done = docker(image, "bash", "valentine.sh", "/tmp/absent1.csv", "/tmp/absent2.csv", "/tmp/out.json")
    # Exit 1 is the tool failing; 125-127 would mean it never ran.
    ok = done.returncode == 1
    print("{}  missing input fails".format("ok  " if ok else "FAIL"))
    failures += not ok

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
