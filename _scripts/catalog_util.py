"""Shared catalog loading and integration-status helpers."""

import re
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = REPO_ROOT / "tools"
CATEGORIES_PATH = REPO_ROOT / "catalog" / "categories.yaml"
INDEX_PATH = REPO_ROOT / "catalog" / "index.yaml"
IMAGES_PATH = REPO_ROOT / "catalog" / "images.yaml"
IMAGES_DOC_PATH = REPO_ROOT / "docs" / "IMAGES.md"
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


def built_images(tool_dir):
    """Image names (without tag) that a tool's docker_build target produces."""
    docker = tool_dir / "docker"
    recipe = make_recipe(docker / "Makefile", "docker_build")
    if recipe is None:
        return set()
    text = (docker / "Makefile").read_text(encoding="utf-8")
    images = set()
    for line in recipe:
        if "docker build" in line:
            images.update(re.findall(r"\s(?:-t|--tag)[ =](\S+)", line))
        if "docker compose build" in line:
            for compose in docker.glob("**/docker-compose.yml"):
                services = load_yaml(compose).get("services", {}).values()
                images.update(s["image"] for s in services if "build" in s and "image" in s)
    return {_untagged(_expand_make(image, text)) for image in images}


def tagged_aliases(tool_dir):
    """Image names (without tag) added by the docker_tag_legacy target."""
    makefile = tool_dir / "docker" / "Makefile"
    recipe = make_recipe(makefile, "docker_tag_legacy") or []
    return {_untagged(line.split()[-1]) for line in recipe if "docker tag" in line}


def _expand_make(value, makefile_text):
    variables = dict(re.findall(r"^(\w+)\s*\?=\s*(\S+)\s*$", makefile_text, re.M))
    return re.sub(r"\$\((\w+)\)", lambda m: variables.get(m.group(1), m.group(0)), value)


def _untagged(image):
    return image.rsplit(":", 1)[0] if ":" in image.rsplit("/", 1)[-1] else image


def image_name_errors(manifests, consumers, document):
    """Drift between manifests, Make targets, catalog/images.yaml and its doc."""
    errors = []
    by_id = {manifest["id"]: manifest for manifest in manifests}

    def declared(manifest):
        return ((manifest.get("execution") or {}).get("docker") or {}).get("image")

    for manifest in manifests:
        image, built = declared(manifest), built_images(manifest["_path"])
        if image and make_recipe(manifest["_path"] / "docker" / "Makefile", "docker_build") is not None:
            if image not in built:
                errors.append("{}: tool.yaml names {} but docker_build produces {}".format(
                    manifest["id"], image, ", ".join(sorted(built)) or "no named image"))

    for entry in consumers:
        requested, tool = entry["requested"], by_id.get(entry["tool"])
        if requested not in document:
            errors.append("docs/IMAGES.md does not mention {}".format(requested))
        if tool is None:
            errors.append("images.yaml: unknown tool {}".format(entry["tool"]))
            continue
        if entry["status"] == "incompatible":
            continue
        provided = built_images(tool["_path"]) | tagged_aliases(tool["_path"])
        if requested not in provided:
            errors.append("images.yaml: no Make target of {} produces {}".format(tool["id"], requested))
    return errors
