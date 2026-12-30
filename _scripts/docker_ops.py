#!/usr/bin/env python3
"""Build or test Docker tools through their Make targets, reporting per tool.

Without tool ids the ci flags of tool.yaml select the tools. Explicit ids run
regardless of the flags. Every selected tool runs even if an earlier one fails;
the exit status is 1 if any failed and 2 for an unknown tool id.
"""

import argparse
import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from catalog_util import (  # noqa: E402
    TOOLS_DIR,
    docker_ci_flags,
    load_manifests,
    target_problem,
)


def select(manifests, operation, tool_ids):
    """(tools to run, [(tool id, note)] of tools not run)."""
    by_id = {manifest["id"]: manifest for manifest in manifests}
    if tool_ids:
        unknown = [tool_id for tool_id in tool_ids if tool_id not in by_id]
        if unknown:
            raise KeyError("unknown tool id: {}".format(", ".join(unknown)))
        return [by_id[tool_id] for tool_id in tool_ids], []
    selected, skipped = [], []
    for manifest in manifests:
        build, test = docker_ci_flags(manifest)
        if build if operation == "build" else test:
            selected.append(manifest)
        elif build:
            skipped.append((manifest["id"], "build-only, ci.docker_test is false"))
    return selected, skipped


def run_tool(manifest, operation):
    """Return (passed, note)."""
    target = "docker_" + operation
    problem = target_problem(manifest["_path"], target)
    if problem:
        return False, problem
    status = subprocess.run(["make", "-C", str(manifest["_path"] / "docker"), target]).returncode
    return status == 0, "" if status == 0 else "make exited with {}".format(status)


def main(argv=None, tools_dir=TOOLS_DIR):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("operation", choices=("build", "test"))
    parser.add_argument("tools", nargs="*", metavar="TOOL")
    args = parser.parse_args(argv)

    try:
        selected, skipped = select(load_manifests(tools_dir), args.operation, args.tools)
    except KeyError as exc:
        print(exc.args[0], file=sys.stderr)
        return 2

    results = []
    for manifest in selected:
        print("==> {} {}".format(args.operation, manifest["id"]), flush=True)
        passed, note = run_tool(manifest, args.operation)
        results.append((manifest["id"], "passed" if passed else "FAILED", note))
    results.extend((tool_id, "skipped", note) for tool_id, note in skipped)

    print("\nDocker {} results:".format(args.operation))
    for tool_id, outcome, note in results:
        print("  {:<20} {:<8} {}".format(tool_id, outcome, note).rstrip())
    if not selected:
        print("  nothing to {}".format(args.operation))
    return 1 if any(outcome == "FAILED" for _, outcome, _ in results) else 0


if __name__ == "__main__":
    sys.exit(main())
