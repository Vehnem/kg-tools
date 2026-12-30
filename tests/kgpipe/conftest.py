"""Collect KGpipe test outcomes into catalog/reports/kgpipe-tasks.json.

A result is recorded for each YAML task case (a direct call of the task) and for
each test marked ``kgpipe_evidence`` (a pipeline run by KGpipe). Error messages
are left out, because they can contain local paths.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "_scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from catalog_util import REPO_ROOT, TOOLS_DIR  # noqa: E402
from kgpipe_catalog import (  # noqa: E402
    REPORT_PATH,
    REPORT_SCHEMA_VERSION,
    discover_test_cases,
    source_hash,
)
from kgpipe_environment import image_info, kgpipe_info  # noqa: E402

_RESULTS = []
_CASES_BY_ID = {case["id"]: case for case in discover_test_cases()}


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "kgpipe: long-running KGpipe task tests that need wrappers; not run in CI",
    )
    config.addinivalue_line(
        "markers",
        "kgpipe_evidence(tool, task): record this pipeline run in the task report",
    )


def pytest_collection_modifyitems(items):
    for item in items:
        marker = item.get_closest_marker("kgpipe_evidence")
        if marker:
            item.user_properties.append(("kgpipe_evidence", dict(marker.kwargs)))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if call.excinfo is not None and report.failed:
        report.user_properties.append(("error_type", call.excinfo.typename))


def _recorded_case(report):
    """id, tool, task, kind and file of a report, or None if it is not evidence."""
    properties = dict(report.user_properties)
    path, _, name = report.nodeid.partition("::")
    marked = properties.get("kgpipe_evidence")
    if marked:
        return {"id": "{}/pipeline:{}".format(marked["tool"], name), "tool": marked["tool"],
                "task": marked["task"], "kind": "pipeline", "path": path}
    case_id = name[name.find("[") + 1:-1] if name.endswith("]") else None
    case = _CASES_BY_ID.get(case_id)
    if case is None:
        return None
    return {"id": case_id, "tool": case["tool"], "task": case["task"], "kind": "direct",
            "path": str(case["path"].relative_to(REPO_ROOT))}


def pytest_runtest_logreport(report):
    if report.when != "call" and not (report.when == "setup" and (report.failed or report.skipped)):
        return
    case = _recorded_case(report)
    if case is None:
        return
    case.update(
        outcome=report.outcome,
        duration_s=round(getattr(report, "duration", 0.0) or 0.0, 3),
        error_type=dict(report.user_properties).get("error_type"),
    )
    _RESULTS.append(case)


def pytest_sessionfinish(session, exitstatus):
    markexpr = (getattr(session.config.option, "markexpr", None) or "").strip()
    if markexpr == "not kgpipe":
        return
    if all(case["outcome"] == "skipped" for case in _RESULTS):
        return  # keep the last report if nothing ran
    hashes, images = {}, {}
    for case in _RESULTS:
        tool, task = case["tool"], case["task"]
        if tool not in hashes:
            hashes[tool] = source_hash(TOOLS_DIR / tool)
        case["sources_sha256"] = hashes[tool]
        if case["outcome"] == "skipped":
            continue
        if (tool, task) not in images:
            images[tool, task] = image_info(tool, task)
        case["image"] = images[tool, task]
    payload = {
        "schema_version": REPORT_SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "command": "python _scripts/manage.py kgpipe-test",
        "pytest_exitstatus": int(exitstatus),
        "kgpipe": kgpipe_info(),
        "cases": _RESULTS,
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
