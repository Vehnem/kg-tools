"""Rules of the lexical matcher. Needs neither KGpipe nor Docker."""

import random
import sys
from pathlib import Path

KGPIPE_DIR = Path(__file__).resolve().parents[1] / "tools" / "lexical-matcher" / "kgpipe"
sys.path.insert(0, str(KGPIPE_DIR))

from lexical_matching import match, normalize, similarity, trigrams  # noqa: E402


def score(first, second):
    return similarity(trigrams(normalize(first)), trigrams(normalize(second)))


def test_normalization_and_score_range():
    assert normalize("  Émile  ZOLA, jr. ") == "emile zola jr"
    assert score("Émile Zola", "emile zola") == 1.0
    assert score("Lovelace, Ada", "Ada Lovelace") == 1.0  # word order does not count
    assert score("Konrad Zuse", "Grace Hopper") == 0.0
    assert 0.0 < score("Charles Babage", "Charles Babbage") < 1.0
    assert score("", "") == 0.0


def test_threshold_is_inclusive_and_zero_scores_never_match():
    source, seed = {"s": ["Alan Turing"]}, {"t": ["A. Turing"]}
    (_, _, found), = match(source, seed, 0.0)
    assert match(source, seed, found) == [("s", "t", found)]
    assert match(source, seed, found + 0.000001) == []
    assert match({"s": ["abc"]}, {"t": ["xyz"]}, 0.0) == []


def test_matching_is_one_to_one_and_prefers_the_higher_score():
    source = {"s1": ["John Smyth"], "s2": ["John Smith"]}
    seed = {"t": ["John Smith"]}
    assert match(source, seed, 0.5) == [("s2", "t", 1.0)]


def test_ties_go_to_the_smallest_ids():
    source = {"s2": ["John Smith"], "s1": ["John Smith"]}
    seed = {"t2": ["John Smith"], "t1": ["John Smith"]}
    assert match(source, seed, 0.8) == [("s1", "t1", 1.0), ("s2", "t2", 1.0)]


def test_best_label_counts_and_missing_labels_never_match():
    source = {"s": ["Countess of Lovelace", "Ada Lovelace"], "empty": [], "dots": ["..."]}
    seed = {"t": ["Ada Lovelace"], "none": []}
    assert match(source, seed, 0.8) == [("s", "t", 1.0)]
    assert match({}, seed, 0.0) == []


def test_input_order_does_not_change_the_result():
    names = ["Ada Lovelace", "Ada Lovelac", "Alan Turing", "Alan Turing", "Grace Hopper"]
    source = [("s{}".format(i), [name]) for i, name in enumerate(names)]
    seed = [("t{}".format(i), [name]) for i, name in enumerate(reversed(names))]
    expected = match(dict(source), dict(seed), 0.5)
    shuffle = random.Random(7).shuffle
    for _ in range(20):
        shuffle(source)
        shuffle(seed)
        assert match(dict(source), dict(seed), 0.5) == expected
