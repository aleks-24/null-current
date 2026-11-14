#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if docker info >/dev/null 2>&1; then
    exec docker compose "$@"
fi
exec sudo docker compose "$@"
