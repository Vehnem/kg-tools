#!/usr/bin/env python3
"""Regression test of the pyJedAI image. Needs Docker and Python 3 only.

Containers run with --network none. Exits non-zero if any check fails.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

FAILURES = []


def check(name, condition, detail=""):
    print("{}  {}".format("ok  " if condition else "FAIL", name), flush=True)
    if not condition:
        FAILURES.append(name)
        if detail:
            print(detail, flush=True)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run(image, work, script, source, target, output, extra=(), arguments=None):
    command = [
        "docker", "run", "--rm", "--pull", "never", "--network", "none",
        "--user", "{}:{}".format(os.getuid(), os.getgid()), "-e", "HOME=/tmp",
        "-v", "{}:/work".format(work),
    ]
    command.extend(extra)
    paths = ["/work/" + p for p in (source, target, output)]
    if arguments is None:
        command.extend([image, "bash", script] + paths)
    else:  # call the Python wrapper directly, with options
        command.extend([image, "python", script, "--file1", paths[0], "--file2", paths[1],
                        "--output", paths[2]] + arguments)
    return subprocess.run(command, capture_output=True, text=True, timeout=600)


def statuses(completed):
    lines = (completed.stdout + "\n" + completed.stderr).splitlines()
    return [json.loads(line.split(" ", 1)[1]) for line in lines if line.startswith("PYJEDAI_STATUS ")]


def pairs(path):
    document = json.loads(path.read_text(encoding="utf-8"))
    return {frozenset((m["id_1"], m["id_2"])) for m in document["matches"]}


def log(completed):
    return "exit {}\n{}\n{}".format(
        completed.returncode, completed.stdout[-2000:], completed.stderr[-3000:])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="kgt/pyjedai:latest")
    image = parser.parse_args().image

    with tempfile.TemporaryDirectory(prefix="pyjedai-smoke-") as temp:
        work = Path(temp)
        write(work / "source/person.csv", "id,name\ns1,The Alice Smith\ns2,Bob Jones\ns3,Nobody Here\n")
        write(work / "target/person.csv", "id,name\nt1,Alice Smith\nt2,Bob Jones\n")
        write(work / "target/film.csv", "id,name\nt9,Zulu Dawn\n")
        write(work / "disjoint.csv", "id,name\nx1,Zulu Dawn\n")
        write(work / "header.csv", "id,name\n")
        write(work / "stop_a.csv", "id,name\na,the and of\n")
        write(work / "stop_b.csv", "id,name\nb,the and of\n")
        write(work / "broken.csv", 'id,name\n1,"unterminated\n2,x\n')
        (work / "nothing").mkdir()
        expected = {frozenset(("s1", "t1")), frozenset(("s2", "t2"))}

        # Known matches, by directory (v2) and by file (v1).
        done = run(image, work, "pyjedai_v2.sh", "source", "target", "v2.json")
        check("directory matching exits 0 without network", done.returncode == 0, log(done))
        if done.returncode == 0:
            check("directory matching finds the known matches", pairs(work / "v2.json") == expected,
                  str(pairs(work / "v2.json")))
            reasons = {p["right"]: p["empty_reason"] for p in statuses(done)[-1]["pairs"]}
            check("a table pair without shared tokens is reported as empty",
                  reasons == {"film.csv": "no_shared_blocks", "person.csv": None}, str(reasons))
        check("no runtime download is attempted", "nltk_data] Error" not in done.stderr, log(done))

        done = run(image, work, "pyjedai.sh", "source/person.csv", "target/person.csv", "v1.json")
        check("file matching finds the known matches",
              done.returncode == 0 and pairs(work / "v1.json") == expected, log(done))

        # Options used by the external KGpipe task.
        write(work / "fuzzy.csv", "id,name\nt1,Alice Smith\nt3,Bob Marley\n")
        for threshold, wanted in ((0.0, {("s1", "t1"), ("s2", "t3")}), (0.9, {("s1", "t1")})):
            done = run(image, work, "cleanclean.py", "source/person.csv", "fuzzy.csv", "opt.json",
                       arguments=["--oriented", "--threshold", str(threshold)])
            found = set()
            if done.returncode == 0:
                matches = json.loads((work / "opt.json").read_text(encoding="utf-8"))["matches"]
                found = {(m["id_1"], m["id_2"]) for m in matches}
            check("oriented matching at threshold {}".format(threshold), found == wanted,
                  "{} {}".format(found, log(done)))

        # Legitimately empty results succeed.
        for name, source, target, reason in (
            ("no shared tokens", "source/person.csv", "disjoint.csv", "no_shared_blocks"),
            ("header-only table", "source/person.csv", "header.csv", "no_records"),
            ("only stopwords (stopword removal is active)", "stop_a.csv", "stop_b.csv", "no_shared_blocks"),
        ):
            done = run(image, work, "pyjedai.sh", source, target, "empty.json")
            ok = (done.returncode == 0 and pairs(work / "empty.json") == set()
                  and statuses(done)[-1]["empty_reason"] == reason)
            check("empty result: " + name, ok, log(done))

        # Invalid input fails with exit 2 and leaves no output.
        for name, script, source, target in (
            ("malformed CSV", "pyjedai.sh", "broken.csv", "target/person.csv"),
            ("missing file", "pyjedai.sh", "absent.csv", "target/person.csv"),
            ("file instead of directory", "pyjedai_v2.sh", "header.csv", "target"),
            ("directory without tables", "pyjedai_v2.sh", "nothing", "target"),
        ):
            write(work / "out.json", "stale output of an earlier run")
            done = run(image, work, script, source, target, "out.json")
            ok = (done.returncode == 2 and not (work / "out.json").exists()
                  and statuses(done)[-1]["status"] == "invalid_input")
            check("invalid input: " + name, ok, log(done))

        # An execution failure fails the container (issue #9: it used to write
        # empty matches and exit 0). Hiding the NLTK data provokes one.
        write(work / "out.json", "stale output of an earlier run")
        done = run(image, work, "pyjedai_v2.sh", "source", "target", "out.json",
                   extra=["--tmpfs", "/usr/local/share/nltk_data"])
        ok = (done.returncode == 1 and not (work / "out.json").exists()
              and statuses(done)[-1]["error"] == "LookupError")
        check("execution failure: missing NLTK data", ok, log(done))

    if FAILURES:
        print("{} check(s) failed".format(len(FAILURES)))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
