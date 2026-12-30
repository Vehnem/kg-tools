"""pyJedAI matching of one pair of CSV tables, shared by both command lines.

A pair of tables without anything to compare gives an empty result and a
reason. Every other problem raises: InvalidInput for unusable input, any other
exception for a failed run.
"""

import json
import os
import re
import sys

import nltk
import pandas as pd

import data_cleaning
import data_reading
from blocking import token_blocking
import block_cleaning
from comparison_cleaning import weighted_edge_pruning
import entity_matching

EXIT_FAILED = 1
EXIT_INVALID_INPUT = 2


class InvalidInput(Exception):
    pass


def require_offline_resources():
    """Fail if the NLTK data is missing and stop pyJedAI downloading it.

    pyJedAI calls nltk.download() on every run. That needs network access and
    may replace the corpus the image was built with.
    """
    nltk.data.find("corpora/stopwords")
    nltk.download = lambda *args, **kwargs: True


def _attributes(value):
    return [name.strip() for name in value.split(",") if name.strip()] if value else []


def _read(file1, file2):
    for path in (file1, file2):
        if not os.path.isfile(path):
            raise InvalidInput("input is not a file: {}".format(path))
    try:
        return data_reading.read(file1, file2)
    except (pd.errors.EmptyDataError, pd.errors.ParserError) as exc:
        raise InvalidInput("cannot read CSV {} or {}: {}".format(file1, file2, exc))


def _has_text(frame, id_column):
    values = frame.drop(columns=[id_column])
    return any(str(value).strip() for row in values.values for value in row)


def match_tables(file1, file2, attr1=None, attr2=None, oriented=False,
                 threshold=0.0):
    """Return (matches, reason). reason is set only when nothing was compared.

    Pairs with a similarity above threshold are returned. With oriented=True, id_1 is always from file1 and id_2 from file2. Without
    it the order within a match follows the pyJedAI graph, as in earlier runs.
    """
    require_offline_resources()
    data = _read(file1, file2)

    df1 = data.dataset_1
    df2 = data.dataset_2
    offset = len(df1)
    id_col1 = data.id_column_name_1
    id_col2 = data.id_column_name_2

    attributes1 = _attributes(attr1)
    attributes2 = _attributes(attr2)
    if not (attributes1 and attributes2):
        attributes1 = []
        attributes2 = []
    for path, frame, names in ((file1, df1, attributes1), (file2, df2, attributes2)):
        unknown = [name for name in names if name not in frame.columns]
        if unknown:
            raise InvalidInput("{} has no column {}".format(path, ", ".join(unknown)))

    if not len(df1) or not len(df2):
        return [], "no_records"
    if not _has_text(df1, id_col1) or not _has_text(df2, id_col2):
        return [], "no_text_values"

    data_cleaning.clean(data)

    blocks = token_blocking.block(data, attributes1, attributes2)
    filtered_blocks = block_cleaning.clean(blocks, data) if blocks else blocks
    if not filtered_blocks:
        # Comparison cleaning divides by zero on an empty block collection.
        return [], "no_shared_blocks"

    candidate_pairs_blocks = weighted_edge_pruning.clean(filtered_blocks, data)
    pairs_graph = entity_matching.match(candidate_pairs_blocks, data, threshold)

    def entity_id(node):
        if node < offset:
            return df1.iloc[node][id_col1]
        return df2.iloc[node - offset][id_col2]

    results = []
    for node1, node2, edge in pairs_graph.edges(data=True):
        if oriented and node1 >= offset:
            node1, node2 = node2, node1
        results.append({
            "id_1": entity_id(node1),
            "id_2": entity_id(node2),
            "score": float(edge.get("weight", 1.0)),
            "id_type": "entity",
        })
    return results, None


def write_er_json(path, matches):
    """Write atomically, so a failed run never leaves a partial output."""
    document = {"matches": matches, "blocks": [], "clusters": []}
    partial = path + ".partial"
    with open(partial, "w", encoding="utf-8") as handle:
        json.dump(document, handle, ensure_ascii=False, indent=4)
    os.replace(partial, path)


def report(status, stream=None, **fields):
    """One machine-readable line: PYJEDAI_STATUS {json}."""
    fields = dict({"status": status}, **fields)
    print("PYJEDAI_STATUS " + json.dumps(fields, sort_keys=True),
          file=stream or sys.stdout, flush=True)


def run(main):
    """Turn exceptions into an exit code and a status line on stderr."""
    try:
        main()
    except InvalidInput as exc:
        report("invalid_input", sys.stderr, message=str(exc))
        sys.exit(EXIT_INVALID_INPUT)
    except Exception as exc:
        import traceback

        traceback.print_exc()
        message = re.sub(r"\x1b\[[0-9;]*m", "", str(exc)).strip().strip("*").strip()
        report("failed", sys.stderr, error=type(exc).__name__, message=message[:2000])
        sys.exit(EXIT_FAILED)
