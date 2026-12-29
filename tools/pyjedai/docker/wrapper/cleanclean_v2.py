"""Match every table of one directory against every table of another one."""

import argparse
import json
import os

import matching


def table_files(directory):
    if not os.path.isdir(directory):
        raise matching.InvalidInput("input is not a directory: {}".format(directory))
    names = sorted(
        name for name in os.listdir(directory)
        if os.path.isfile(os.path.join(directory, name))
    )
    if not names:
        raise matching.InvalidInput("no tables in input directory: {}".format(directory))
    return names


def main():
    parser = argparse.ArgumentParser(description='Entity Resolution with optional blocking attributes')
    parser.add_argument('--file1', required=True, help='directory of source CSV tables')
    parser.add_argument('--file2', required=True, help='directory of target CSV tables')
    parser.add_argument('--attr1', required=False, help='comma seperated list of attributes to block for Dataset 1')
    parser.add_argument('--attr2', required=False, help='comma seperated list of attributes to block for Dataset 2')
    parser.add_argument('--output', required=True, help='output path for EM_JSON')
    parser.add_argument('--oriented', action='store_true', help='always put the source entity into id_1')

    parser.add_argument('--threshold', type=float, default=0.0,
                        help='keep pairs with a similarity above this value')

    args = parser.parse_args()

    if os.path.isfile(args.output):
        os.remove(args.output)

    left_files = table_files(args.file1)
    right_files = table_files(args.file2)

    pair_dir = args.output + ".tmp"
    os.makedirs(pair_dir, exist_ok=True)

    pair_files = []
    pairs = []
    for left_file in left_files:
        for right_file in right_files:
            try:
                matches, reason = matching.match_tables(
                    os.path.join(args.file1, left_file),
                    os.path.join(args.file2, right_file),
                    args.attr1, args.attr2, oriented=args.oriented, threshold=args.threshold)
            except Exception:
                print("Matching {} and {} failed".format(left_file, right_file), flush=True)
                matching.report("pair_failed", left=left_file, right=right_file)
                raise
            pair_file = os.path.join(pair_dir, "{}_{}.json".format(left_file, right_file))
            matching.write_er_json(pair_file, matches)
            pair_files.append(pair_file)
            pairs.append({"left": left_file, "right": right_file,
                          "matches": len(matches), "empty_reason": reason})

    # Best match per id_1 over all pairs written by this run.
    selected_matches = {}
    for pair_file in pair_files:
        with open(pair_file, "r", encoding="utf-8") as f:
            for match in json.load(f)["matches"]:
                best = selected_matches.get(match["id_1"])
                if best is None or best["score"] < match["score"]:
                    selected_matches[match["id_1"]] = match

    matching.write_er_json(args.output, list(selected_matches.values()))
    matching.report("ok", matches=len(selected_matches), pairs=pairs)


if __name__ == '__main__':
    matching.run(main)
