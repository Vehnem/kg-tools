# Lexical matcher

A CPU-only baseline for entity matching between two RDF graphs, to test matching
and fusion without Docker, services or model downloads. It adds no dependency:
the matching uses the Python standard library, and `rdflib` comes with KGpipe.

KGpipe task: `kgtools_lexical_rdf_matching`, defined in
[`kgpipe/kgtools_lexical.py`](kgpipe/kgtools_lexical.py).

| | |
| --- | --- |
| Inputs | `source` and `kg` (the seed graph), both N-Triples |
| Output | `output`, KGpipe `ER_JSON`; `id_1` is the source entity, `id_2` the seed entity |
| `similarity_threshold` | keep scores of at least this value, 0 to 1, default 0.8 |
| `label_predicates` | space separated IRIs, default `rdfs:label`, `skos:prefLabel`, `skos:altLabel` |

## Rules

- **Entities** are IRI subjects with a literal of a label predicate. Blank nodes
  are ignored. Language tags are not looked at.
- **Normalization:** Unicode NFKD, accents removed, case folded, every run of
  other than letters and digits becomes one space.
- **Score:** Dice coefficient of the character trigrams of each word (padded with
  two spaces before and one after), from 0 to 1, rounded to 6 digits. Word order
  does not count: `Lovelace, Ada` and `Ada Lovelace` score 1. With several
  labels, the best pair of labels counts.
- **One-to-one:** pairs are taken from the highest score down, and each entity is
  used once. KGpipe fusion clusters matches, so two source entities linked to one
  seed entity would be merged with each other.
- **Ties** go to the smaller source IRI, then the smaller seed IRI. This is
  repeatable but arbitrary: two seed entities with the same label are not told
  apart.
- **Missing labels:** an entity without one (or with punctuation only) is never
  matched. This is not an error.
- A pair with a score of 0 is never a match, even at threshold 0.
- **Output** is sorted by `id_1`, then `id_2`. Unreadable input fails the task and
  leaves no output.

Scores are not comparable with those of other matchers. KGpipe's
`fusion_first_value` has its own cutoff and by default drops scores of 0.5 or
below. Set its `entity_matching_threshold` to 0 to let the matcher's threshold
decide.

## Scalability

Every source entity is compared with every seed entity that shares at least one
trigram with it, which for names is most of them, so the run time grows with the
product of the sizes. All candidate pairs at or above the threshold are held in
memory. Measured on one core with synthetic two-word names and threshold 0.8:

| Entities per graph | Time |
| --- | --- |
| 1,000 | 0.6 s |
| 5,000 | 16 s |
| 10,000 | 66 s |

It is a baseline for small graphs, not for MovieKG-sized ones.

## Example: two thresholds

With a KGpipe environment (see [docs/EXTERNAL_TASKS.md](../../docs/EXTERNAL_TASKS.md)),
from the repository root:

```bash
for t in 080 070; do
  kgpipe exec tools/lexical-matcher/kgpipe/pipeline/pipeline.yaml fuse_at_$t \
    --module-path tools/lexical-matcher/kgpipe/kgtools_lexical.py \
    --package kgpipe_tasks.entity_resolution.fusion.preference \
    --data-dir /tmp/lexical-$t --result /tmp/lexical-$t/result.nt
done
diff <(sort /tmp/lexical-080/result.nt) <(sort /tmp/lexical-070/result.nt)
```

The inputs are in [`kgpipe/example/`](kgpipe/example/), with the expected graphs
`expected_080.nt` and `expected_070.nt`.

| Source label | Seed label | Score | 0.8 | 0.7 |
| --- | --- | --- | --- | --- |
| Ada Lovelace | ada lovelace | 1.0 | link | link |
| Charles Babage | Charles Babbage | 0.903 | link | link |
| Grace B. M. Hopper | Grace Hopper | 0.867 | link | link |
| A. Turing | Alan Turing | 0.762 | — | **link** |
| Konrad Zuse | none | — | — | — |

The one link that changes moves the birth year to the seed entity. At 0.8 the
graph has a separate entity:

```
<http://example.org/person/turing> <.../ontology/birthYear> "1912"^^xsd:gYear
<http://example.org/person/turing> rdfs:label "A. Turing"
```

At 0.7 those are gone (the seed already has a label, and fusion keeps one), and
the graph has `<http://kg.org/resource/turing> <.../ontology/birthYear> "1912"`.
