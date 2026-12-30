# pyJedAI

Entity matching of CSV tables with [pyJedAI](https://github.com/AI-team-UoA/pyJedAI) 0.3.6.

```bash
make -C tools/pyjedai/docker docker_build docker_test
docker run --rm -v "$PWD:/data" kgt/pyjedai bash pyjedai.sh /data/a.csv /data/b.csv /data/matches.json
docker run --rm -v "$PWD:/data" kgt/pyjedai bash pyjedai_v2.sh /data/tablesA /data/tablesB /data/matches.json
```

Input tables are comma separated, the first column is the id. `pyjedai_v2.sh`
matches every table of one directory against every table of the other and keeps
the best match per `id_1`. Matching needs no network access.

Output is ER_JSON. The score is the TF-IDF cosine similarity of character
3-grams. As in earlier runs, `id_1` is not always the entity of the first input.
The Python scripts `cleanclean.py` and `cleanclean_v2.py` accept `--oriented`
to fix that and `--threshold` to keep only pairs above a similarity.

## Results and errors

| Exit | Meaning |
| --- | --- |
| 0 | Output written. It may have no matches: a table without records or text, or no shared tokens |
| 1 | Matching failed, no output |
| 2 | Unusable input (missing or malformed file, directory without tables), no output |

One `PYJEDAI_STATUS {json}` line describes the run, on stderr if it failed.

## KGpipe

KGpipe's `pyjedai_entity_matching` and `pyjedai_entity_matching_v2` run the two
scripts above. `kgpipe/kgtools_pyjedai.py` is the external reference task, see
[External KGpipe tasks](../../docs/EXTERNAL_TASKS.md).
