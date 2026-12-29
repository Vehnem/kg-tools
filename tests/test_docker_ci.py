"""The Docker runner and workflow generator. Needs make, not Docker."""

import sys
from pathlib import Path

import pytest
import yaml

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "_scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import docker_ops  # noqa: E402
import gen_ci  # noqa: E402
from catalog_util import docker_ci_errors, image_name_errors, load_manifests  # noqa: E402


def make_tool(tools, tool_id, build, test, makefile):
    docker = tools / tool_id / "docker"
    docker.mkdir(parents=True)
    (tools / tool_id / "tool.yaml").write_text(
        yaml.safe_dump({"id": tool_id, "ci": {"docker_build": build, "docker_test": test}}))
    (docker / "Makefile").write_text(makefile)


def recipes(build="touch built", test="touch tested"):
    return "docker_build:\n\t{}\n\ndocker_test:\n\t{}\n".format(build, test)


def ran(tools, tool_id, marker):
    return (tools / tool_id / "docker" / marker).exists()


@pytest.fixture
def tools(tmp_path):
    make_tool(tmp_path, "good", True, True, recipes())
    make_tool(tmp_path, "build-only", True, False, recipes())
    make_tool(tmp_path, "unbuilt", False, False, recipes())
    return tmp_path


def test_successful_and_build_only_tools(tools, capfd):
    assert docker_ops.main(["build"], tools_dir=tools) == 0
    assert docker_ops.main(["test"], tools_dir=tools) == 0
    assert ran(tools, "good", "built") and ran(tools, "good", "tested")
    assert ran(tools, "build-only", "built")
    assert not ran(tools, "build-only", "tested")
    assert not ran(tools, "unbuilt", "built")
    assert "build-only, ci.docker_test is false" in capfd.readouterr().out


@pytest.mark.parametrize("operation", ["build", "test"])
def test_a_failure_is_reported_and_other_tools_still_run(tools, operation, capfd):
    make_tool(tools, "bad", True, True, recipes(build="false", test="false"))
    make_tool(tools, "zz-after", True, True, recipes())
    assert docker_ops.main([operation], tools_dir=tools) == 1
    assert ran(tools, "zz-after", "built" if operation == "build" else "tested")
    out = capfd.readouterr().out
    assert "bad" in out and "FAILED" in out


@pytest.mark.parametrize("recipe", ['echo "Not implemented yet"', "false || true", "-false"])
def test_a_test_that_cannot_fail_is_rejected(tools, recipe):
    make_tool(tools, "fake", True, True, recipes(test=recipe))
    assert docker_ops.main(["test", "fake"], tools_dir=tools) == 1
    with pytest.raises(ValueError, match="fake"):
        gen_ci.discover_docker_tools(tools)


def test_test_without_build_is_unsupported(tools):
    make_tool(tools, "odd", False, True, recipes())
    manifest = next(m for m in load_manifests(tools) if m["id"] == "odd")
    assert docker_ci_errors(manifest["_path"], manifest) == [
        "odd: ci.docker_test=true requires ci.docker_build=true"]


def test_missing_target_and_unknown_tool(tools):
    make_tool(tools, "no-test", True, False, "docker_build:\n\ttrue\n")
    assert docker_ops.main(["test", "no-test"], tools_dir=tools) == 1
    assert docker_ops.main(["test", "nope"], tools_dir=tools) == 2


def test_workflow_matrix_and_check(tools, tmp_path):
    workflow = tmp_path / "docker-matrix.yml"
    assert gen_ci.main(["--check"], tools_dir=tools, workflow_path=workflow) == 1
    assert gen_ci.main([], tools_dir=tools, workflow_path=workflow) == 0
    assert gen_ci.main(["--check"], tools_dir=tools, workflow_path=workflow) == 0

    text = workflow.read_text()
    job = yaml.safe_load(text)["jobs"]["docker"]
    assert job["strategy"]["fail-fast"] is False
    assert job["strategy"]["matrix"]["include"] == [
        {"tool": "build-only", "test": False}, {"tool": "good", "test": True}]
    assert "|| true" not in text and "continue-on-error" not in text
    test_step = next(s for s in job["steps"] if s.get("name", "").startswith("Test "))
    assert test_step["if"] == "${{ matrix.test }}"


def test_image_name_drift(tools):
    build = "IMAGE ?= kgt/named\nTAG ?= latest\n\ndocker_build:\n\tdocker build -t $(IMAGE):$(TAG) .\n"
    alias = "\ndocker_tag_legacy:\n\tdocker tag $(IMAGE):$(TAG) old/named:latest\n"
    make_tool(tools, "named", True, False, build + alias)
    (tools / "named" / "tool.yaml").write_text(yaml.safe_dump(
        {"id": "named", "execution": {"docker": {"image": "kgt/named"}}}))
    manifests = load_manifests(tools)

    def errors(requested, document="kgt/named old/named other/named", status="verified"):
        return image_name_errors(
            manifests, [{"requested": requested, "tool": "named", "status": status}], document)

    assert errors("kgt/named") == [] and errors("old/named") == []
    assert "no Make target" in errors("other/named")[0]
    assert errors("other/named", status="incompatible") == []
    assert "does not mention" in errors("kgt/named", document="")[0]

    (tools / "named" / "tool.yaml").write_text(yaml.safe_dump(
        {"id": "named", "execution": {"docker": {"image": "kgt/renamed"}}}))
    drift = image_name_errors(load_manifests(tools), [], "")
    assert drift == ["named: tool.yaml names kgt/renamed but docker_build produces kgt/named"]
