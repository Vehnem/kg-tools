"""Shared catalog loading and integration-status helpers."""

import re
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = REPO_ROOT / "tools"
CATEGORIES_PATH = REPO_ROOT / "catalog" / "categories.yaml"
INDEX_PATH = REPO_ROOT / "catalog" / "index.yaml"
GITHUB_REPO = "https://github.com/vehnem/kg-tools"


def load_yaml(path):
    with open(str(path), encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_category_meta():
    return load_yaml(CATEGORIES_PATH).get("categories", {})


def load_featured_ids():
    featured = load_yaml(INDEX_PATH).get("featured", [])
    return list(featured) if featured else []


def load_manifests(tools_dir=TOOLS_DIR):
    manifests = []
    for path in sorted(Path(tools_dir).glob("*/tool.yaml")):
        if path.parent.name == "_template":
            continue
        data = load_yaml(path)
        data["_path"] = path.parent
        manifests.append(data)
    return manifests


def humanize_category(key):
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", key)
    if not spaced:
        return key
    return spaced[0] + spaced[1:].lower()


def has_wrapper(tool_dir):
    docker = tool_dir / "docker"
    if (docker / "wrapper").is_dir():
        return True
    if docker.is_dir():
        for path in docker.iterdir():
            if path.is_file() and "wrapper" in path.name.lower():
                return True
    return False


def has_local_kgpipe(tool_dir):
    kgpipe_dir = tool_dir / "kgpipe"
    if not kgpipe_dir.is_dir():
        return False
    return any(kgpipe_dir.iterdir())


def kgpipe_refs(manifest):
    return list(manifest.get("kgpipe", {}).get("task_refs") or [])


def require_featured_ids(manifests, featured_ids):
    by_id = {m["id"]: m for m in manifests}
    missing = [tool_id for tool_id in featured_ids if tool_id not in by_id]
    if missing:
        raise SystemExit(
            "catalog/index.yaml featured ids not found: {}".format(", ".join(missing))
        )
    return by_id


def docker_ci_flags(manifest):
    """(docker_build, docker_test) as declared in tool.yaml."""
    ci = manifest.get("ci") or {}
    return bool(ci.get("docker_build")), bool(ci.get("docker_test"))


def make_recipe(makefile, target):
    """Recipe lines of a Make target, or None if the target does not exist."""
    if not makefile.is_file():
        return None
    recipe = None
    header = re.compile(r"^{}\s*:(?!=)".format(re.escape(target)))
    for line in makefile.read_text(encoding="utf-8").splitlines():
        if header.match(line):
            recipe = []
        elif recipe is not None:
            if line.startswith("\t"):
                recipe.append(line.strip())
            elif line.strip() and not line.startswith("#"):
                break
    return recipe


def target_problem(tool_dir, target):
    """Why a Make target cannot tell success from failure, or None."""
    recipe = make_recipe(tool_dir / "docker" / "Makefile", target)
    if recipe is None:
        return "docker/Makefile has no {} target".format(target)
    commands = [line for line in recipe if line.lstrip("@-+ ") and not line.lstrip("@-+ ").startswith("#")]
    if all(line.lstrip("@+ ").startswith("echo ") for line in commands):
        return "{} is a placeholder that always succeeds".format(target)
    if any(line.lstrip("@+ ").startswith("-") or re.search(r"\|\|\s*(true|:)\b", line) for line in commands):
        return "{} ignores command failures".format(target)
    return None


def docker_ci_errors(tool_dir, manifest):
    """Unsupported ci flag combinations and targets that cannot fail."""
    build, test = docker_ci_flags(manifest)
    errors = []
    if test and not build:
        errors.append("ci.docker_test=true requires ci.docker_build=true")
    for target, enabled in (("docker_build", build), ("docker_test", test)):
        if enabled:
            problem = target_problem(tool_dir, target)
            if problem:
                errors.append("ci.{}=true but {}".format(target, problem))
    return ["{}: {}".format(tool_dir.name, error) for error in errors]
