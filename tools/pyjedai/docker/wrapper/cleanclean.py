import argparse
import os

import matching


def main():
    parser = argparse.ArgumentParser(description='Entity Resolution with optional blocking attributes')
    parser.add_argument('--file1', required=True, help='path to file1')
    parser.add_argument('--file2', required=True, help='path to file2')
    parser.add_argument('--attr1', required=False, help='comma seperated list of attributes to block for Dataset 1')
    parser.add_argument('--attr2', required=False, help='comma seperated list of attributes to block for Dataset 2')
    parser.add_argument('--output', required=True, help='output path for EM_JSON')
    parser.add_argument('--oriented', action='store_true', help='always put the file1 entity into id_1')

    parser.add_argument('--threshold', type=float, default=0.0,
                        help='keep pairs with a similarity above this value')

    args = parser.parse_args()

    if os.path.isfile(args.output):
        os.remove(args.output)

    matches, reason = matching.match_tables(
        args.file1, args.file2, args.attr1, args.attr2, oriented=args.oriented, threshold=args.threshold)
    matching.write_er_json(args.output, matches)
    matching.report("ok", matches=len(matches), empty_reason=reason)


if __name__ == '__main__':
    matching.run(main)
