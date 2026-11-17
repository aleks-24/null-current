#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

if [[ ! -s .env || ! -s secrets/postgres_password ]]; then
    printf '%s\n' 'Deployment configuration is missing. Restore a backup, or run bash ops/init.sh for a new Office.' >&2
    exit 1
fi

services=(proxy)
[[ ! -s secrets/tunnel_token ]] || services+=(tunnel)
[[ ! -f secrets/agents_enabled ]] || services+=(agent-runner)
exec bash ops/compose.sh up -d --wait "${services[@]}"
