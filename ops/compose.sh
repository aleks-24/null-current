#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
files=()
if [[ -f secrets/agents_enabled && ${1:-} != -f ]]; then
    files=(-f compose.yaml -f compose.agents.yaml)
fi
if docker info >/dev/null 2>&1; then
    exec docker compose "${files[@]}" "$@"
fi
exec sudo docker compose "${files[@]}" "$@"
