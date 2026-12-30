"""The KGpipe task table shows only what a recorded run supports."""

import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "_scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from gen_pages import render_task_catalog, task_table_row  # noqa: E402
from kgpipe_catalog import evidence, load_task_report, tasks_in_source  # noqa: E402


def row(task="demo_task", cases=("demo/a", "demo/b"), local=True, stub=False):
    return {"task": task, "tool": "demo", "local": local, "stub": stub,
            "tests": [{"id": case} for case in cases]}


def result(case_id, outcome, kind="direct", task="demo_task", **extra):
    return dict({"id": case_id, "task": task, "outcome": outcome, "kind": kind}, **extra)


def report(*cases, **extra):
    return dict({"generated_at": "2026-01-02T03:04:05Z", "cases": list(cases)}, **extra)


def status(cases, kind="direct", current_hash=None):
    return evidence(row(), kind, report(*cases), current_hash)["status"]


def test_empty_report_shows_every_task_as_untested():
    page = render_task_catalog([row(), row("other", cases=(), local=False)],
                               {"generated_at": None, "cases": []}, {})
    assert "No results are recorded." in page
    assert page.count("<td>untested</td>") == 4
    assert "<strong>0</strong><span>passed in KGpipe</span>" in page
    assert "KGpipe (reference)" in page
    assert "label-green" not in page


def test_mixed_outcomes():
    assert status([result("demo/a", "passed"), result("demo/b", "passed")]) == "passed"
    assert status([result("demo/a", "passed"), result("demo/b", "failed")]) == "failed"
    assert status([result("demo/a", "skipped"), result("demo/b", "skipped")]) == "skipped"
    assert status([result("demo/a", "passed"), result("demo/b", "skipped")]) == "partial"
    assert status([result("demo/a", "passed")]) == "partial"  # demo/b was not run
    assert status([result("demo/removed", "passed")]) == "untested"


def test_direct_results_are_not_pipeline_results():
    direct = [result("demo/a", "passed"), result("demo/b", "passed")]
    assert status(direct, kind="pipeline") == "untested"
    pipeline = [result("demo/pipeline:run", "passed", kind="pipeline")]
    assert status(pipeline, kind="pipeline") == "passed"
    assert status(pipeline) == "untested"


def test_changed_sources_mark_results_outdated():
    cases = [result("demo/a", "passed", sources_sha256="old")]
    assert evidence(row(), "direct", report(*cases), "new")["outdated"]
    assert not evidence(row(), "direct", report(*cases), "old")["outdated"]
    assert "outdated" in task_table_row(row(), report(*cases), "new")


def test_row_shows_date_revision_and_image():
    found = report(
        result("demo/pipeline:run", "passed", kind="pipeline",
               image={"ref": "kgt/demo:latest", "id": "sha256:" + "ab" * 32}),
        kgpipe={"revision": "c" * 40},
    )
    cells = task_table_row(row(), found)
    assert "2026-01-02<br>KGpipe cccccccccccc<br><code>kgt/demo:latest</code> abababababab" in cells
    assert "passed 1/1" in cells


def test_old_report_without_revision_or_kind():
    old = report({"id": "demo/a", "task": "demo_task", "outcome": "passed"})
    cells = task_table_row(row(cases=("demo/a",)), old)
    assert "passed 1/1" in cells and "revision not recorded" in cells


def test_missing_and_damaged_report(tmp_path):
    assert load_task_report(tmp_path / "none.json")["cases"] == []
    damaged = tmp_path / "damaged.json"
    for content in ("{", "[]", '{"cases": 1}'):
        damaged.write_text(content, encoding="utf-8")
        loaded = load_task_report(damaged)
        assert loaded["cases"] == [] and loaded["unreadable"]
        assert "could not be read" in render_task_catalog([row()], loaded, {})


def test_tasks_are_found_in_both_registration_styles():
    source = '''
@Registry.task(input_spec={})
def decorated(inputs, outputs):
    return run()

def planned(inputs, outputs):
    """Not yet."""
    raise NotImplementedError("later")

task = KgTask(name="planned_task", function=planned)
'''
    assert tasks_in_source(source) == {"decorated": False, "planned_task": True}
    assert ", stub" in task_table_row(row(stub=True), report())
