"""Run the external pyJedAI task through the KGpipe CLI and check its report.

Needs Docker, the pyJedAI image and KGpipe in this Python environment.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("kgpipe")

TOOL = Path(__file__).resolve().parents[2] / "tools" / "pyjedai" / "kgpipe"
MODULE = TOOL / "kgtools_pyjedai.py"
CATALOG = TOOL / "pipeline" / "pipeline.yaml"
FIXTURES = TOOL / "tests" / "fixtures"
TASK = "kgtools_pyjedai_csv_matching"
EVIDENCE = pytest.mark.kgpipe_evidence(tool="pyjedai", task=TASK)


def kgpipe(command, data_dir, *options):
    environment = dict(os.environ, KGPIPE_SYS_KG_URL="memory://")
    return subprocess.run(
        [str(Path(sys.executable).parent / "kgpipe"), command, str(CATALOG), "pyjedai_csv_match",
         "--module-path", str(MODULE), "--data-dir", str(data_dir),
         "--result", str(data_dir / "matches.json")] + list(options),
        capture_output=True, text=True, env=environment, timeout=600)


def execution_report(data_dir):
    reports = list(data_dir.glob("runs/*/report.json"))
    assert len(reports) == 1, reports
    return json.loads(reports[0].read_text(encoding="utf-8"))


def log(done):
    return "{}\n{}".format(done.stdout[-3000:], done.stderr[-3000:])


@pytest.mark.kgpipe
def test_plan_resolves_the_external_task(tmp_path):
    done = kgpipe("plan", tmp_path, "--format", "json")
    assert done.returncode == 0, log(done)
    assert TASK in done.stdout
    assert not (tmp_path / "matches.json").exists()


@pytest.mark.kgpipe
@EVIDENCE
def test_execution_output_and_report(tmp_path):
    done = kgpipe("exec", tmp_path)
    assert done.returncode == 0, log(done)

    matches = json.loads((tmp_path / "matches.json").read_text(encoding="utf-8"))["matches"]
    assert {(m["id_1"], m["id_2"]) for m in matches} == {("s1", "t1"), ("s2", "t2")}

    report = execution_report(tmp_path)
    assert report["status"] == "success"
    assert [(task["task"], task["status"]) for task in report["tasks"]] == [(TASK, "success")]


@pytest.mark.kgpipe
@EVIDENCE
def test_failed_tool_is_reported(tmp_path):
    done = kgpipe("exec", tmp_path, "--input", str(FIXTURES / "malformed.csv"))
    assert done.returncode == 1, log(done)
    assert not (tmp_path / "matches.json").exists()

    report = execution_report(tmp_path)
    assert report["status"] == "failed"
    task = report["tasks"][0]
    assert task["status"] == "failed"
    assert "pyJedAI rejected the input" in json.dumps(task)
