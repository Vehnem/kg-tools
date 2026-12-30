"""Deterministic one-to-one matching of labelled entities. Standard library only.

See ../README.md for the definition of normalization, score and tie rules.
"""

import unicodedata
from collections import Counter, defaultdict


def normalize(label):
    """Without accents and case; runs of other than letters and digits are one space."""
    text = "".join(
        char for char in unicodedata.normalize("NFKD", label) if not unicodedata.combining(char)
    ).casefold()
    return " ".join("".join(char if char.isalnum() else " " for char in text).split())


def trigrams(normalized):
    """Character trigrams of each word, padded with two spaces before and one after."""
    grams = Counter()
    for word in normalized.split():
        padded = "  {} ".format(word)
        grams.update(padded[index:index + 3] for index in range(len(padded) - 2))
    return grams


def similarity(first, second):
    """Dice coefficient of two trigram multisets, from 0.0 to 1.0."""
    total = sum(first.values()) + sum(second.values())
    return 2.0 * sum((first & second).values()) / total if total else 0.0


def _profiles(entities):
    """Trigrams per label, for entities that have a usable label."""
    profiles = {}
    for entity, labels in entities.items():
        usable = sorted({normalize(label) for label in labels} - {""})
        if usable:
            profiles[entity] = [trigrams(label) for label in usable]
    return profiles


def match(source, seed, threshold):
    """Return ``[(source_id, seed_id, score)]``, sorted by the two ids.

    ``source`` and ``seed`` map an entity id to its labels. A pair's score is the
    best similarity of any two of their labels, rounded to 6 digits. Pairs with
    a score of at least ``threshold`` and above 0 are taken from the highest
    score down, ties by source id and then seed id, using every entity once.
    """
    seeds = _profiles(seed)
    index = defaultdict(set)
    for entity, profiles in seeds.items():
        for grams in profiles:
            for gram in grams:
                index[gram].add(entity)

    candidates = []
    for source_id, profiles in _profiles(source).items():
        near = set()
        for grams in profiles:
            for gram in grams:
                near.update(index.get(gram, ()))
        for seed_id in near:
            score = round(max(similarity(a, b) for a in profiles for b in seeds[seed_id]), 6)
            if score >= threshold and score > 0:
                candidates.append((-score, source_id, seed_id))

    used_source, used_seed, matches = set(), set(), []
    for negative, source_id, seed_id in sorted(candidates):
        if source_id not in used_source and seed_id not in used_seed:
            used_source.add(source_id)
            used_seed.add(seed_id)
            matches.append((source_id, seed_id, -negative))
    return sorted(matches)
