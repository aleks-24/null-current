#!/bin/sh
set -eu
umask 077

profile="$HOME/.local/share/null-current/go-monitor"
workspace=${1:?OpenCode workspace ID required}
runner=${2:-}
export OPENCODE_GO_WORKSPACE_ID="$workspace"
export XDG_CONFIG_HOME="$profile/config" XDG_DATA_HOME="$profile/data"
export XDG_CACHE_HOME="$profile/cache" XDG_STATE_HOME="$profile/state"
cd "$profile"

exec 9>poll.lock
flock -n 9 || exit 0
snapshot=$(mktemp "$profile/usage.XXXXXX")
known_hosts=$(mktemp "$profile/hosts.XXXXXX")
trap 'rm -f -- "$snapshot" "$known_hosts"' EXIT

timeout 40 "$profile/bin/opencode" api --standalone GET /api/experimental/usage/limits 2>/dev/null \
  | python3 "$profile/check-go-usage.py" --console-json > "$snapshot" || test -s "$snapshot"
mv -f -- "$snapshot" "$profile/latest.json"

if [ -s "$profile/routing.json" ]; then
  python3 "$profile/route-go-models.py" "$profile" || true
fi

if [ -n "$runner" ]; then
  secrets="$HOME/null-current/secrets"
  { printf '[%s]:2222 ' "$runner"; cat "$secrets/runner_host_ed25519.pub"; } > "$known_hosts"
  ssh -p 2222 -i "$secrets/runner_client_ed25519" -o BatchMode=yes -o ConnectTimeout=5 \
    -o ServerAliveInterval=5 -o ServerAliveCountMax=2 \
    -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$known_hosts" -o IdentitiesOnly=yes "node@$runner" \
    'umask 077; target=$(mktemp /workspace/.go-usage.XXXXXX) && cat > "$target" && mv -f -- "$target" /workspace/.null-current-go-usage.json' \
    < "$profile/latest.json"
fi
