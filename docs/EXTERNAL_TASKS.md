# External KGpipe tasks

A tool in this repository can offer a KGpipe task without any change to
KGpipe. KGpipe imports the file you pass with `--module-path`.

The reference example is
[`tools/pyjedai/kgpipe/kgtools_pyjedai.py`](../tools/pyjedai/kgpipe/kgtools_pyjedai.py).

## Who owns what

| Part | Where | Responsibility |
| --- | --- | --- |
| Executable | `docker/Dockerfile` | Pinned tool and data, works without network access |
| Wrapper | `docker/wrapper/` | Command line, output format, exit code |
| Task registration | `kgpipe/<module>.py` | `@Registry.task` with a name of its own, prefixed `kgtools_` |
| Ports | `input_spec`, `output_spec` of the task | Only there. `tool.yaml` lists names in `kgpipe.task_refs`, no formats |
| Configuration | `config_spec` of the task | Parameters the wrapper really honours, with defaults and ranges |
| Errors | wrapper and task | See below |

The function name is the task name. A second task with a built-in's name is
rejected by the registry, so always choose a distinct one.

## Errors and empty results

| Case | Wrapper exit | Task |
| --- | --- | --- |
| Matches found, or nothing to match | 0, output written | succeeds, `matches` may be empty |
| Unusable input | 2, no output | raises `ValueError` |
| The tool failed | any other non-zero, no output | raises `RuntimeError` |

Never turn an exception into an empty result. Write the output atomically and
remove a stale one first: KGpipe skips a task whose outputs already exist.

The pyJedAI wrapper prints one `PYJEDAI_STATUS {json}` line: on stdout for
success (with `empty_reason` per table pair), on stderr for failures.

## Test cases

A case is `tools/<id>/kgpipe/tests/<name>.yaml` ([schema](../catalog/schema/kgpipe_task_test.schema.json)):
`task`, `inputs`, `outputs`, optional `config`. A failure case adds
`expect_error` with a part of the message; it passes only if the task fails and
leaves no output. ER_JSON is compared without regard to the order of matches and
with scores to 6 digits. A case calls the task function directly.

Add a pipeline catalog (`kgpipe/pipeline/pipeline.yaml`) and a test as in
[`tests/kgpipe/test_external_pipeline.py`](../tests/kgpipe/test_external_pipeline.py)
to check planning, execution, the output and the execution report.

## Recorded evidence

`python _scripts/manage.py kgpipe-test` writes
[`catalog/reports/kgpipe-tasks.json`](../catalog/reports/kgpipe-tasks.json): the
outcome of each case, the KGpipe commit, the image id and a hash of the tool's
`docker/` and `kgpipe/` files. The catalog page shows a result as *outdated* when
that hash no longer matches.

- A YAML case counts as a **direct task test**.
- A pytest test counts as a **KGpipe run** if it is marked
  `@pytest.mark.kgpipe_evidence(tool="<id>", task="<task>")`. Mark only tests
  that execute a pipeline, not ones that only plan it.
- A task defined here must read its image from `KGTOOLS_<ID>_IMAGE` (`-` becomes
  `_`) and default to the image in `tool.yaml`, so that the recorded image is the
  one that ran.

To record a result: build the image, run the command above, then
`python _scripts/manage.py generate pages`, and commit both files. Run all cases
together, because each run replaces the report. A run with everything skipped
keeps the old report.



Tested with KGpipe `b646ea690b3f531763329f7be48da3cc7f7b1681`, Python 3.12.
Needs Docker and [uv](https://docs.astral.sh/uv/). From a directory that will
hold both checkouts:

```bash
git clone https://github.com/ScaDS/KGpipe.git
git -C KGpipe checkout b646ea690b3f531763329f7be48da3cc7f7b1681
(cd KGpipe && uv sync --locked --no-dev)
git clone https://github.com/Vehnem/kg-tools.git
cd kg-tools
source ../KGpipe/.venv/bin/activate
uv pip install -r _scripts/requirements-kgpipe-test.txt

make -C tools/pyjedai/docker docker_build docker_test
export KGPIPE_SYS_KG_URL=memory://   # no system graph server needed
python _scripts/manage.py check
python _scripts/manage.py kgpipe-test
```

To test another image tag, build it with `TAG=dev` and
`export KGTOOLS_PYJEDAI_IMAGE=kgt/pyjedai:dev`.

The pipeline by hand:

```bash
kgpipe exec tools/pyjedai/kgpipe/pipeline/pipeline.yaml pyjedai_csv_match \
  --module-path tools/pyjedai/kgpipe/kgtools_pyjedai.py \
  --data-dir /tmp/pyjedai-example --result /tmp/pyjedai-example/matches.json
```

Expected: `matches.json` pairs `s1`–`t1` and `s2`–`t2`, and
`/tmp/pyjedai-example/runs/*/report.json` has status `success`.

`kgpipe-test` rewrites `catalog/reports/kgpipe-tasks.json`, see
[Recorded evidence](#recorded-evidence).
