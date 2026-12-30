# Contributing to kg-tools

Thank you for contributing to the kg-tools catalog.

## Adding a new tool

1. Copy `tools/_template/` to `tools/<id>/` (use lowercase id with hyphens).
2. Create `tools/<id>/tool.yaml` following the [JSON schema](catalog/schema/tool.schema.json).
3. Add a `tools/<id>/README.md` with install/run examples.
4. For Docker tools, put build context in `tools/<id>/docker/` with:
   - `Dockerfile` with pinned versions
   - `Makefile` with targets: `docker_build`, `docker_test`, `docker_help`;
     build `$(IMAGE):$(TAG)` with `IMAGE ?= kgt/<id>` and `TAG ?= latest`
   - `test/smoke_test.py` (or similar) that checks output content and a failure,
     run by `docker_test`
5. Validate locally:

```bash
pip install -r _scripts/requirements.txt
python _scripts/manage.py validate
python _scripts/manage.py generate readme
python _scripts/manage.py generate pages
```

6. If CI should build your image, set `ci.docker_build: true` in `tool.yaml`,
   and `ci.docker_test: true` only if `docker_test` really tests it. A test that
   cannot fail (`echo`, `|| true`) is rejected. Then run:

```bash
python _scripts/manage.py generate ci
python _scripts/manage.py build <id>
python _scripts/manage.py test <id>
```

## `tool.yaml` guidelines

- **Do not** duplicate KGpipe `input_spec` / `output_spec` — those live in KGpipe `kgpipe_tasks`.
- Use `kgpipe.task_refs` only as documentation links to existing KGpipe task names.
- Set `execution.docker.image` to the image name **without** tag (e.g. `kgt/paris`).
- Pick `kind` and `categories` from [catalog/categories.yaml](catalog/categories.yaml).
- `description` is shown in [tools/README.md](tools/README.md) and the GitHub Pages catalog.

## Docker image naming

Use the `kgt/<tool-id>` convention so KGpipe wrappers can reference images consistently:

```bash
docker build -t kgt/<tool-id> .
```

## Test data

Prefer fixtures from [kg-testdata](https://github.com/Vehnem/kg-testdata). Document paths in `tool.yaml` `testdata` and in your README.

## KGpipe task tests

To offer a runnable KGpipe task, follow
[docs/EXTERNAL_TASKS.md](docs/EXTERNAL_TASKS.md).

A pytest case is YAML at `tools/<id>/kgpipe/tests/<name>.yaml` with `task`,
`inputs`, `outputs`, and optional `config` (the three objects a `KgTask`
function receives). See
[catalog/schema/kgpipe_task_test.schema.json](catalog/schema/kgpipe_task_test.schema.json)
and the PyJedAI example
`tools/pyjedai/kgpipe/tests/csv_matching.yaml`.

These tests are **not** run in CI: they need Docker wrappers and can take a long
time. Run them locally, then regenerate Pages and commit both
`catalog/reports/kgpipe-tasks.json` and `docs/index.md`:

```bash
pip install -r _scripts/requirements-kgpipe-test.txt
python _scripts/manage.py kgpipe-test
python _scripts/manage.py generate pages
```

The Pages catalog has a second table with the recorded result of each task.
Changing a tool's `docker/` or `kgpipe/` files marks its results as outdated, so
regenerate Pages after such a change, or `check` fails. See
[Recorded evidence](docs/EXTERNAL_TASKS.md#recorded-evidence).

## Pull request checklist

- [ ] `tool.yaml` passes `python _scripts/manage.py validate`
- [ ] `README.md` updated for the tool (and `tools/README.md` / `docs/index.md` via `gen_readme.py` and `gen_pages.py`)
- [ ] Upstream URL and license noted
- [ ] `make -C tools/<id>/docker docker_build docker_test` succeeds (if docker tool)
- [ ] `python _scripts/manage.py check` and `python -m pytest tests` pass
- [ ] For a KGpipe task: the checks in [docs/EXTERNAL_TASKS.md](docs/EXTERNAL_TASKS.md) pass
- [ ] For an image KGpipe asks for: `catalog/images.yaml` and `docs/IMAGES.md` updated
- [ ] `kgpipe.task_refs` added when a KGpipe wrapper exists (documentation only)

## Catalog maintenance

Use `python _scripts/manage.py check` to run the fast validation checks locally.
Docker builds and tests are available as `manage.py build` and `manage.py test`.
See [_scripts/README.md](_scripts/README.md) for the complete command and script
reference.
