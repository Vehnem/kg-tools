# Docker images and KGpipe compatibility

Audited against [ScaDS/KGpipe](https://github.com/ScaDS/KGpipe) at `b646ea690b3f531763329f7be48da3cc7f7b1681`.
The machine-readable list is [`catalog/images.yaml`](../catalog/images.yaml).
`python _scripts/manage.py check` fails if a manifest, a Make build tag, that
list and this page drift apart.

New builds use `kgt/<id>`. No image is published. Build each one locally.

## Images of the MovieKG pipelines

| KGpipe asks for | Obtain it | Command KGpipe runs | Status |
| --- | --- | --- | --- |
| `kgt/paris` | `make -C tools/paris/docker docker_build` | `bash paris.sh <source.nt> <seed.nt> <outdir>` | verified |
| `kgt/valentine` | `make -C tools/valentine/docker docker_build` | `bash valentine.sh <a.csv> <b.csv> <out.json>`, `bash valentine_v2.sh <dirA> <dirB> <out.json> 500` | verified |
| `kgt/pyjedai` | `make -C tools/pyjedai/docker docker_build` | `bash pyjedai.sh <a.csv> <b.csv> <out.json>`, `bash pyjedai_v2.sh <dirA> <dirB> <out.json>` | verified |
| `kgt/corenlp` | `make -C tools/corenlp/docker docker_build` | `bash openie.sh <text> <outdir>` | verified |
| `kgtool/corenlp` (old name) | `make -C tools/corenlp/docker docker_build docker_tag_legacy` | `java -cp * edu.stanford.nlp.pipeline.StanfordCoreNLP -annotators ...,kbp -file <text> -outputDirectory <outdir>` | verified |
| `local/spotlight` (old name) | `make -C tools/dbpedia-spotlight/docker docker_build docker_tag_legacy` | `spotlight.sh en`, then HTTP on port 80 | unverified |

"Verified" means KGpipe's built-in task ran successfully on tiny inputs, using
images already on the audit machine. The commands were also run by each tool's
`docker_test` (`make -C tools/<id>/docker docker_test`), except the KBP command,
which was run directly on `kgt/corenlp`.

`docker_tag_legacy` replaces a local image of the old name, so it is never part
of `docker_build`.

Build somewhere else than `latest` with `TAG`, so that a working image is not
replaced:

```bash
make -C tools/paris/docker docker_build docker_test TAG=dev
```

## Build inputs

| Tool | Pinned | Not pinned |
| --- | --- | --- |
| pyjedai | base image digest, every Python package (`requirements.lock`), `torch==2.8.0+cpu`, NLTK stopwords (commit and sha256) | PyPI artifacts are pinned by version, not hash |
| paris | base image digest, PARIS 0.3 jar (sha256) | Alpine 3.7 packages (`apk upgrade`) |
| valentine | base image digest, every Python package (`requirements.lock`) | artifact hashes |
| corenlp | base image digest (deprecated `adoptopenjdk`), CoreNLP 4.5.8 jar (sha256) | apt packages |
| dbpedia-spotlight | upstream `spotlight-docker` commit for `nif-21.vm` | `maven:3.8.6-jdk-8` base, Spotlight 1.1 jar (no checksum), language model downloaded at run time (newest version) |

Built and tested after pinning: pyjedai, paris and valentine. **Not** built:
corenlp (the download host was unreachable; the jar checksum matches the jar in
the existing image, and the commands above were verified on that image) and
dbpedia-spotlight.

The pyJedAI image uses the CPU build of torch. KGpipe gives containers no GPU,
and the wrapper only computes TF-IDF similarities. For the CUDA build add
`--build-arg TORCH_VERSION=2.8.0` to `docker build`.

## Reproducible build of record

pyJedAI 0.3.6, from `tools/pyjedai/docker`:

```bash
make docker_build docker_test TAG=dev
docker image inspect kgt/pyjedai:dev --format '{{.Id}}'
```

Built on 2026-12-29 (linux/amd64, Docker 28.3.3): image
`sha256:5d4f904b215b4623a82d1e94824c10b6bb584bcef34791a3457bc374ed24a297`,
2.9 GB (the earlier unpinned image with CUDA torch was 13.1 GB). All 15 checks
of `docker_test` passed with `--network none`. A rebuild has the same contents
but not the same image id, because file times differ.

| Input | Value |
| --- | --- |
| Base | `python:3.9.25-trixie@sha256:da5aee29682d12a6649f51c8d6f15b87deb3e6c524b923c41d0cb3304d07c913` |
| Packages | `requirements.lock` (pyjedai 0.3.6), `torch==2.8.0+cpu` |
| NLTK stopwords | nltk_data `550b6625bcef1f2abff2ff770a5a0d272c9c6b2a`, sha256 `48c0e52d8b52546e827f53761fb30300c0ab94f70660d28bd65ba0a86270946b` |

### Comparison with a released run

The image above was run with `pyjedai_v2.sh` on the released stage-1 input of
the large MovieKG `rdf_b` run. It produced 22,586 matches, the released number.
Counted without direction, 5 pairs are only in the released output and 5 only in
the new one; one further pair has `id_1` and `id_2` swapped. Pairs found by both
have identical scores. The cause of the differences was not investigated. The
other stages were not compared.

## Spotlight and the released MovieKG runs

The released runs were replayed with `local/spotlight`, built from the upstream
repository's own `dockerfile`, and the English model of 2022-07-16. The image
built here uses a different base and the newest model, so it is not expected to
reproduce those runs. Keep the old image and model volume for that.

## Gaps

| Image | Problem | Next step |
| --- | --- | --- |
| `kgtool/limes` | No build target. `tools/limes` is a Java HTTP service, KGpipe calls `limes rdf-matching`. The adapter also passes `str(Data)` instead of the path. | kg-tools#14 |
| `kgtool/rebel` | No build target. The Dockerfile copies a missing directory and installs no model libraries. KGpipe calls `rebel_extract.py`, which does not exist, and passes `str(Data)`. | kg-tools#17 |
| `kgt/pellet` | No build target. The Dockerfile builds the newest upstream commit. | Pin and add targets |
| `kgt/falcon` | The compose build now names the image, not verified by a build. KGpipe does not start it and calls `http://localhost:5000`. | Verify with Elasticsearch data |
| `kgt/stanford-openie` | The build fails: the Dockerfile expects files outside its build context. It used to tag its image `kgt/corenlp`. | Repair or retire |
| `kgt/flora` | Clones the newest upstream commit, no test. | Pin and add a test |
| `kgt/agreementmaker` | Command verified; base image not pinned by digest, no `docker_test`. | Add a test |

Changes needed outside kg-tools (not made):

- KGpipe `experiments/moviekg/Makefile` runs `make docker_build` in
  `kgtools/<tool>`. The directories are now `tools/<id>/docker`.
- KGpipe's LIMES and REBEL adapters need the path, not the `Data` object.
