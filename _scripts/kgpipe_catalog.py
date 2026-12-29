"""Discover KGpipe tasks, pytest cases, and collected local reports."""

import ast
import hashlib
import json
import subprocess
from pathlib import Path

from catalog_util import TOOLS_DIR, kgpipe_refs, load_yaml

REPORT_PATH = Path(__file__).resolve().parents[1] / "catalog" / "reports" / "kgpipe-tasks.json"
TEST_SCHEMA_PATH = (
    Path(__file__).resolve().parents[1] / "catalog" / "schema" / "kgpipe_task_test.schema.json"
)

REPORT_SCHEMA_VERSION = 2
EVIDENCE_KINDS = ("direct", "pipeline")


def iter_kgpipe_test_files():
    for path in sorted(TOOLS_DIR.glob("*/kgpipe/tests/*.yaml")):
        if path.parent.parent.parent.name == "_template":
            continue
        yield path


def load_test_case(path):
    data = load_yaml(path)
    if not isinstance(data, dict):
        data = {}
    task = data.get("task") or path.stem
    tool_id = path.parents[2].name
    return {
        "id": "{}/{}".format(tool_id, path.stem),
        "task": task,
        "tool": tool_id,
        "path": path,
        "description": data.get("description") or "",
        "inputs": dict(data.get("inputs") or {}),
        "outputs": dict(data.get("outputs") or {}),
        "config": dict(data.get("config") or {}),
        "expect_error": data.get("expect_error"),
        "raw": data,
    }


def discover_test_cases():
    return [load_test_case(path) for path in iter_kgpipe_test_files()]


def _name_of(node):
    """``task`` for the expressions ``task``, ``Registry.task`` and ``task(...)``."""
    if isinstance(node, ast.Call):
        node = node.func
    if isinstance(node, ast.Attribute):
        return node.attr
    return getattr(node, "id", None)


def _is_stub(function):
    body = [node for node in function.body
            if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant))]
    return (len(body) == 1 and isinstance(body[0], ast.Raise)
            and _name_of(body[0].exc) == "NotImplementedError")


def tasks_in_source(source):
    """{task name: is_stub} for tasks a module defines, read without importing it."""
    tree = ast.parse(source)
    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    tasks = {}
    for function in functions.values():
        for decorator in function.decorator_list:
            if _name_of(decorator) == "task":
                tasks[function.name] = _is_stub(function)
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and _name_of(node) == "KgTask"):
            continue
        keywords = {keyword.arg: keyword.value for keyword in node.keywords}
        name = keywords.get("name")
        if isinstance(name, ast.Constant):
            function = functions.get(_name_of(keywords.get("function")))
            tasks[name.value] = function is not None and _is_stub(function)
    return tasks


def local_tasks(tool_dir):
    tasks = {}
    for path in sorted((tool_dir / "kgpipe").glob("*.py")):
        tasks.update(tasks_in_source(path.read_text(encoding="utf-8")))
    return tasks


def collect_kgpipe_tasks(manifests):
    """One row per task name: refs, locally defined KgTasks, and test cases."""
    by_name = {}

    def ensure(name, tool_id, local=False):
        row = by_name.setdefault(
            name,
            {
                "task": name,
                "tool": tool_id,
                "local": False,
                "stub": False,
                "tests": [],
            },
        )
        if local:
            row["local"] = True
        if row["tool"] != tool_id and local:
            row["tool"] = tool_id
        return row

    for manifest in manifests:
        tool_id = manifest["id"]
        tool_dir = manifest["_path"]
        for ref in kgpipe_refs(manifest):
            ensure(ref, tool_id)
        for name, stub in local_tasks(tool_dir).items():
            ensure(name, tool_id, local=True)["stub"] = stub

    for case in discover_test_cases():
        row = ensure(case["task"], case["tool"], local=False)
        row["tests"].append(case)

    return sorted(by_name.values(), key=lambda row: (row["tool"], row["task"]))


def load_task_report(path=REPORT_PATH):
    """The collected report. A missing or damaged file yields no results."""
    empty = {"generated_at": None, "cases": []}
    if not path.is_file():
        return empty
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return dict(empty, unreadable=True)
    if not isinstance(data, dict) or not isinstance(data.get("cases", []), list):
        return dict(empty, unreadable=True)
    data.setdefault("generated_at", None)
    data["cases"] = [case for case in data.get("cases", []) if isinstance(case, dict)]
    return data


def source_hash(tool_dir):
    """Hash of a tool's wrapper and task files, to recognise outdated results.

    Covers tracked and not ignored files under docker/ and kgpipe/, except
    Markdown. None if git cannot list them.
    """
    try:
        listed = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard",
             "--", "docker", "kgpipe"],
            cwd=str(tool_dir), capture_output=True, check=True,
        ).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError):
        return None
    digest = hashlib.sha256()
    for name in sorted(set(listed.split("\0")) - {""}):
        path = tool_dir / name
        if name.endswith(".md") or not path.is_file():
            continue
        content = hashlib.sha256(path.read_bytes()).hexdigest()
        digest.update("{}\0{}\n".format(name, content).encode("utf-8"))
    return digest.hexdigest()


def evidence(row, kind, report, current_hash=None):
    """What the report says about one task for one kind of run.

    status is untested, passed, failed, skipped or partial (not every known case
    passed). outdated means the tool's files changed after the run.
    """
    known = {case["id"] for case in row["tests"]} if kind == "direct" else set()
    results = [
        case for case in report.get("cases") or []
        if case.get("task") == row["task"]
        and case.get("kind", "direct") == kind
        and (kind != "direct" or case.get("id") in known)
    ]
    passed = sum(1 for case in results if case.get("outcome") == "passed")
    total = len(known | {case.get("id") for case in results})
    outcomes = {case.get("outcome") for case in results}
    if not results:
        status = "untested"
    elif outcomes & {"failed", "error"}:
        status = "failed"
    elif passed == total:
        status = "passed"
    elif outcomes == {"skipped"}:
        status = "skipped"
    else:
        status = "partial"
    outdated = current_hash is not None and any(
        case.get("sources_sha256") not in (None, current_hash) for case in results
    )
    return {"status": status, "passed": passed, "total": total,
            "outdated": outdated, "results": results}
