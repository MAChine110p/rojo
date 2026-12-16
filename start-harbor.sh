#!/usr/bin/env bash
set -uo pipefail

repo_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd) || exit 1
log_dir="$repo_dir/../log"
mkdir -p -- "$log_dir" || exit 1
run_dir=$(mktemp -d "$log_dir/harbor-run-XXXXXXXX") || exit 1
run_dir=$(cd -- "$run_dir" && pwd) || exit 1
printf 'Harbor 日志目录 %s\n' "$run_dir"

(
    set -e
    cd -- "$repo_dir"
    if ! command -v harbor >/dev/null; then
        export PATH="$HOME/.local/bin:$PATH"
    fi
    if ! command -v harbor >/dev/null; then
        printf '找不到 Harbor CLI，请安装 Harbor 0.28.0 并确认它在 PATH 中。\n' >&2
        exit 127
    fi

    export ISAAC_BACKEND_DIR="${ISAAC_BACKEND_DIR:-$repo_dir/isaac_backend}"

    task_args=()
    if [[ ! -f jobs/harbor-isaac/droid_006/task.toml ]]; then
        python3 isaac_backend/package_harbor.py --out "$run_dir/tasks"
        task_args=(-p "$run_dir/tasks/droid_006")
    fi

    exec harbor run -c harbor.yaml "${task_args[@]}" "$@" --jobs-dir "$run_dir/jobs"
) 2>&1 | tee "$run_dir/console.log"
statuses=("${PIPESTATUS[@]}")
status=${statuses[0]}
if [[ "$status" -eq 0 ]]; then
    status=${statuses[1]}
fi
printf '%s\n' "$status" >"$run_dir/exit-status"
exit "$status"
