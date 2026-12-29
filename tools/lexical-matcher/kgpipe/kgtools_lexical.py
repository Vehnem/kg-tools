"""External KGpipe task: lexical entity matching of two RDF graphs.

Load it with ``--module-path tools/lexical-matcher/kgpipe/kgtools_lexical.py``.
No Docker, service or model is needed.
"""

import json
import os
import sys
from pathlib import Path

from rdflib import Graph, Literal, URIRef

from kgpipe.common import BasicTaskCategoryCatalog, DataFormat, Registry
from kgpipe.common.model.configuration import (
    ConfigurationDefinition,
    Parameter,
    ParameterType,
)

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from lexical_matching import match  # noqa: E402

DEFAULT_THRESHOLD = 0.8
DEFAULT_LABEL_PREDICATES = " ".join([
    "http://www.w3.org/2000/01/rdf-schema#label",
    "http://www.w3.org/2004/02/skos/core#prefLabel",
    "http://www.w3.org/2004/02/skos/core#altLabel",
])

_CONFIG = ConfigurationDefinition(
    name="kgtools_lexical_rdf_matching",
    description="Character trigram similarity of entity labels",
    parameters=[
        Parameter(
            name="similarity_threshold",
            description="Keep pairs with at least this similarity",
            native_keys=["similarity_threshold"],
            datatype=ParameterType.number,
            default_value=DEFAULT_THRESHOLD,
            required=False,
            minimum=0.0,
            maximum=1.0,
        ),
        Parameter(
            name="label_predicates",
            description="Space separated predicate IRIs whose literals are labels",
            native_keys=["label_predicates"],
            datatype=ParameterType.string,
            default_value=DEFAULT_LABEL_PREDICATES,
            required=False,
        ),
    ],
)


def _value(config, name, default):
    for binding in config.bindings if config is not None else []:
        if binding.parameter.name == name:
            return binding.value
    return default


def _labels(path, predicates):
    """{entity IRI: [labels]} from an N-Triples file. Blank nodes are ignored."""
    graph = Graph()
    try:
        with open(path, "rb") as stream:
            graph.parse(stream, format="nt")
    except Exception as exc:
        raise ValueError("Cannot read N-Triples from {}: {}".format(path, exc)) from exc
    labels = {}
    for predicate in predicates:
        for subject, value in graph.subject_objects(URIRef(predicate)):
            if isinstance(subject, URIRef) and isinstance(value, Literal):
                labels.setdefault(str(subject), []).append(str(value))
    return labels


@Registry.task(
    input_spec={"source": DataFormat.RDF_NTRIPLES, "kg": DataFormat.RDF_NTRIPLES},
    output_spec={"output": DataFormat.ER_JSON},
    description="Match source and seed entities by the similarity of their labels",
    category=[BasicTaskCategoryCatalog.entity_matching],
    config_spec=_CONFIG,
)
def kgtools_lexical_rdf_matching(inputs, outputs, config=None):
    """id_1 of every match is a source entity, id_2 a seed (``kg``) entity."""
    output = outputs["output"].path
    if output.exists():
        output.unlink()
    threshold = float(_value(config, "similarity_threshold", DEFAULT_THRESHOLD))
    predicates = str(_value(config, "label_predicates", DEFAULT_LABEL_PREDICATES)).split()
    if not predicates:
        raise ValueError("label_predicates is empty")

    matches = match(
        _labels(inputs["source"].path, predicates),
        _labels(inputs["kg"].path, predicates),
        threshold,
    )
    document = {
        "matches": [
            {"id_1": source, "id_2": seed, "score": score, "id_type": "entity"}
            for source, seed, score in matches
        ],
        "blocks": [],
        "clusters": [],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(output.name + ".partial")
    partial.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    os.replace(str(partial), str(output))
