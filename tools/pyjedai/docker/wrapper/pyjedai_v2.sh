#!/bin/bash
# bash pyjedai_v2.sh path/to/source path/to/target path/to/output.json
set -euo pipefail

if [ "$#" -ne 3 ]; then
  echo "usage: bash pyjedai_v2.sh <source> <target> <output.json>" >&2
  exit 2
fi

exec python cleanclean_v2.py --file1 "$1" --file2 "$2" --output "$3"
