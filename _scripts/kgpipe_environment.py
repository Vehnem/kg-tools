"""Which KGpipe and which images a local test run used."""

import json
import os
import subprocess
from pathlib import Path

from catalog_util import IMAGES_PATH, TOOLS_DIR, load_yaml
from kgpipe_catalog import local_tasks


def _output(*command, **options):
    try:
        done = subprocess.run(command, capture_output=True, text=True, check=True, **options)
    except (OSError, subprocess.CalledProcessError):
        return None
    return done.stdout.strip()


def kgpipe_info():
    """Version and commit of the installed KGpipe. Unknown values are None."""
    info = {"version": None, "revision": None, "dirty": None}
    try:
        from importlib import metadata

        import kgpipe

        distribution = metadata.distribution("kgpipe")
    except (ImportError, LookupError):
        return info
    info["version"] = distribution.version
    direct_url = json.loads(distribution.read_text("direct_url.json") or "{}")
    commit = direct_url.get("vcs_info", {}).get("commit_id")
    if commit:
        return dict(info, revision=commit, dirty=False)
    source = Path(kgpipe.__file__).resolve()
    directory = str(source.parent)
    # Only trust git if it tracks KGpipe itself, not a repository around a venv.
    if _output("git", "ls-files", "--error-unmatch", source.name, cwd=directory) is None:
        return info
    info["revision"] = _output("git", "rev-parse", "HEAD", cwd=directory)
    changes = _output("git", "status", "--porcelain", "--untracked-files=no", cwd=directory)
    info["dirty"] = None if changes is None else bool(changes)
    return info


def image_reference(tool, task):
    """The image a task runs.

    Tasks defined here read KGTOOLS_<TOOL>_IMAGE and default to the manifest.
    KGpipe's own tasks use the name listed in catalog/images.yaml.
    """
    docker = load_yaml(TOOLS_DIR / tool / "tool.yaml").get("execution", {}).get("docker", {})
    default = None
    if docker.get("image"):
        default = "{}:{}".format(docker["image"], docker.get("tag", "latest"))
    if task in local_tasks(TOOLS_DIR / tool):
        variable = "KGTOOLS_{}_IMAGE".format(tool.upper().replace("-", "_"))
        return os.environ.get(variable, default)
    for image in load_yaml(IMAGES_PATH).get("images", []):
        if task in image.get("used_by", []):
            return image["requested"]
    return default


def image_info(tool, task):
    reference = image_reference(tool, task)
    if not reference:
        return None
    return {
        "ref": reference,
        "id": _output("docker", "image", "inspect", "--format", "{{.Id}}", reference),
    }
