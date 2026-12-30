"""Run the lexical matcher with KGpipe fusion and check the resulting graph.

Needs KGpipe in this Python environment, no Docker.
"""

import json
import os
import random
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("kgpipe")

TOOL = Path(__file__).resolve().parents[2] / "tools" / "lexical-matcher" / "kgpipe"
EXAMPLE = TOOL / "example"
TASK = "kgtools_lexical_rdf_matching"
FUSION = "fusion_first_value"
EVIDENCE = pytest.mark.kgpipe_evidence(tool="lexical-matcher", task=TASK)


def execute(pipeline, data_dir, *options):
    environment = dict(os.environ, KGPIPE_SYS_KG_URL="memory://")
    return subprocess.run(
        [str(Path(sys.executable).parent / "kgpipe"), "exec", str(TOOL / "pipeline" / "pipeline.yaml"),
         pipeline, "--module-path", str(TOOL / "kgtools_lexical.py"),
         "--package", "kgpipe_tasks.entity_resolution.fusion.preference",
         "--data-dir", str(data_dir), "--result", str(data_dir / "result.nt")] + list(options),
        capture_output=True, text=True, env=environment, timeout=600)


def triples(path):
    return sorted(line for line in path.read_text(encoding="utf-8").splitlines() if line)


def execution_report(data_dir):
    reports = list(data_dir.glob("runs/*/report.json"))
    assert len(reports) == 1, reports
    return json.loads(reports[0].read_text(encoding="utf-8"))


@pytest.mark.kgpipe
@EVIDENCE
@pytest.mark.parametrize("threshold", ["080", "070"])
def test_matching_and_fusion(threshold, tmp_path):
    done = execute("fuse_at_" + threshold, tmp_path)
    assert done.returncode == 0, done.stderr[-3000:]
    assert triples(tmp_path / "result.nt") == triples(EXAMPLE / "expected_{}.nt".format(threshold))

    report = execution_report(tmp_path)
    assert report["status"] == "success"
    assert [(task["task"], task["status"]) for task in report["tasks"]] == [
        (TASK, "success"), (FUSION, "success")]


@pytest.mark.kgpipe
@EVIDENCE
def test_shuffled_input_gives_the_same_graph(tmp_path):
    inputs = {}
    for name in ("source", "seed"):
        lines = triples(EXAMPLE / (name + ".nt"))
        random.Random(3).shuffle(lines)
        inputs[name] = tmp_path / (name + ".nt")
        inputs[name].write_text("\n".join(lines) + "\n", encoding="utf-8")
    done = execute("fuse_at_070", tmp_path / "run",
                   "--input", str(inputs["source"]), "--seed", str(inputs["seed"]))
    assert done.returncode == 0, done.stderr[-3000:]
    assert triples(tmp_path / "run" / "result.nt") == triples(EXAMPLE / "expected_070.nt")


@pytest.mark.kgpipe
@EVIDENCE
def test_failed_matching_stops_the_pipeline(tmp_path):
    done = execute("fuse_at_080", tmp_path,
                   "--input", str(TOOL / "tests" / "fixtures" / "malformed.nt"))
    assert done.returncode == 1, done.stderr[-3000:]
    assert not (tmp_path / "result.nt").exists()
    report = execution_report(tmp_path)
    assert report["status"] == "failed"
    assert "Cannot read N-Triples" in json.dumps(report["tasks"][0])
