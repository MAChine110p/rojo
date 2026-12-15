#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if [[ -z "${ISAAC_PYTHON:-}" ]]; then
    : "${ISAAC_SIM_ROOT:?Set ISAAC_SIM_ROOT to the installed Isaac Sim directory or set ISAAC_PYTHON}"
    ISAAC_PYTHON="$ISAAC_SIM_ROOT/python.sh"
fi
exec "$ISAAC_PYTHON" isaac_backend/run.py "$@"
