#!/usr/bin/env python3
"""Smoke test of the PARIS image. Needs Docker and Python 3 only."""

import argparse
import subprocess
import sys

# Runs inside the container, so no root-owned files are left on the host.
MATCH = r"""
set -e
mkdir /tmp/in
for s in a b; do
  for p in "1 Alice 111" "2 Bob 222"; do
    set -- $p
    echo "<http://$s.example/p$1> <http://$s.example/name> \"$2\" ."
    echo "<http://$s.example/p$1> <http://$s.example/phone> \"$3\" ."
  done > /tmp/in/$s.nt
done
bash paris.sh /tmp/in/a.nt /tmp/in/b.nt /tmp/out > /tmp/paris.log 2>&1 || { tail -20 /tmp/paris.log >&2; exit 1; }
# Later iterations may be empty, so take the pairs of all of them.
cat /tmp/out/*_eqv.tsv | cut -f1,2 | sort -u
"""


def docker(image, *command):
    return subprocess.run(
        ["docker", "run", "--rm", "--pull", "never", "--network", "none", image] + list(command),
        capture_output=True, text=True, timeout=600)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="kgt/paris:latest")
    image = parser.parse_args().image
    failures = 0

    done = docker(image, "bash", "-c", MATCH)
    pairs = {tuple(line.split("\t")) for line in done.stdout.splitlines() if line.strip()}
    expected = {("http://a.example/p%d" % i, "http://b.example/p%d" % i) for i in (1, 2)}
    ok = done.returncode == 0 and pairs == expected
    print("{}  known matches".format("ok  " if ok else "FAIL"))
    if not ok:
        failures += 1
        print("exit {}\n{}\n{}".format(done.returncode, done.stdout, done.stderr[-3000:]))

    done = docker(image, "bash", "paris.sh", "/tmp/absent1.nt", "/tmp/absent2.nt", "/tmp/out")
    # Exit 1 is the tool failing; 125-127 would mean it never ran.
    ok = done.returncode == 1
    print("{}  missing input fails".format("ok  " if ok else "FAIL"))
    failures += not ok

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
