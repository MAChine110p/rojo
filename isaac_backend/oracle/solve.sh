#!/bin/sh
set -eu
solution_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec python3 "$solution_dir/replay.py" "$solution_dir/actions.json"
