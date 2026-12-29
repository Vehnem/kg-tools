"""Reference external KGpipe task: pyJedAI entity matching of CSV tables.

Load it with ``--module-path tools/pyjedai/kgpipe/kgtools_pyjedai.py``. See
docs/EXTERNAL_TASKS.md. The task name differs from KGpipe's built-in
``pyjedai_entity_matching*`` tasks, which stay untouched.
"""

import os

from kgpipe.common import BasicTaskCategoryCatalog, Data, DataFormat, Registry
from kgpipe.common.io import get_docker_volume_bindings, remap_data_path_for_container
from kgpipe.common.model.configuration import (
    ConfigurationDefinition,
    Parameter,
    ParameterType,
)
from kgpipe.execution import docker_client

# Override to run a locally built tag, e.g. kgt/pyjedai:dev.
IMAGE_VARIABLE = "KGTOOLS_PYJEDAI_IMAGE"
DEFAULT_IMAGE = "kgt/pyjedai:latest"
DEFAULT_THRESHOLD = 0.5

_CONFIG = ConfigurationDefinition(
    name="kgtools_pyjedai_csv_matching",
    description="pyJedAI TF-IDF character 3-gram matching",
    parameters=[
        Parameter(
            name="similarity_threshold",
            description="Keep pairs with a similarity above this value",
            native_keys=["--threshold"],
            datatype=ParameterType.number,
            default_value=DEFAULT_THRESHOLD,
            required=False,
            minimum=0.0,
            maximum=1.0,
        ),
    ],
)


def _threshold(config):
    for binding in config.bindings if config is not None else []:
        if binding.parameter.name == "similarity_threshold":
            return float(binding.value)
    return DEFAULT_THRESHOLD


@Registry.task(
    input_spec={"source": DataFormat.CSV, "target": DataFormat.CSV},
    output_spec={"output": DataFormat.ER_JSON},
    description="pyJedAI entity matching of two CSV tables or two directories of tables",
    category=[BasicTaskCategoryCatalog.entity_matching],
    config_spec=_CONFIG,
    see_also=["https://github.com/AI-team-UoA/pyJedAI"],
    backend="docker",
)
def kgtools_pyjedai_csv_matching(inputs, outputs, config=None):
    """id_1 of every match is a source entity, id_2 a target entity.

    Raises ValueError for invalid input and RuntimeError if the tool fails. An
    output with no matches is a successful run.
    """
    source, target, output = inputs["source"], inputs["target"], outputs["output"]
    for slot, data in (("source", source), ("target", target)):
        if not data.path.exists():
            raise ValueError("{} does not exist: {}".format(slot, data.path))
    if source.path.is_dir() != target.path.is_dir():
        raise ValueError("source and target must both be files or both directories")
    script = "cleanclean_v2.py" if source.path.is_dir() else "cleanclean.py"

    output.path.parent.mkdir(parents=True, exist_ok=True)
    volumes, host_to_container = get_docker_volume_bindings([source, target, output])

    def inside(data: Data) -> str:
        return str(remap_data_path_for_container(data, host_to_container).path)

    run = docker_client(
        image=os.environ.get(IMAGE_VARIABLE, DEFAULT_IMAGE),
        command=[
            "python", script,
            "--file1", inside(source),
            "--file2", inside(target),
            "--output", inside(output),
            "--threshold", str(_threshold(config)),
            "--oriented",
        ],
        volumes=volumes,
    )
    try:
        run()
    except RuntimeError as exc:
        # The wrapper exits 2 for input it cannot use.
        if getattr(exc.__cause__, "exit_status", None) == 2:
            raise ValueError("pyJedAI rejected the input: {}".format(exc)) from exc
        raise
    if not output.path.is_file():
        raise RuntimeError("pyJedAI exited successfully without writing {}".format(output.path))
