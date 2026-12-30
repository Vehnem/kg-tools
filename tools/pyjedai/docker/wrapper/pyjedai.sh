#!/bin/bash
# bash pyjedai.sh path/to/source path/to/target path/to/output.json
set -euo pipefail

if [ "$#" -ne 3 ]; then
  echo "usage: bash pyjedai.sh <source> <target> <output.json>" >&2
  exit 2
fi

exec python cleanclean.py --file1 "$1" --file2 "$2" --output "$3"
