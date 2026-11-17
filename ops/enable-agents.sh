#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
umask 077
test -s .env
test -s secrets/postgres_password
mkdir -p secrets
for key in runner_host_ed25519 runner_client_ed25519; do
    [[ -s secrets/$key ]] || ssh-keygen -q -t ed25519 -N '' -f "secrets/$key"
done
chmod 600 secrets/runner_client_ed25519
# Keep old runner accounts out of the host key while the image is replaced.
chmod 000 secrets/runner_host_ed25519
# The runner copies this public key to a root-owned file at startup.
chmod 644 secrets/runner_client_ed25519.pub
bash ops/compose.sh -f compose.yaml -f compose.agents.yaml build agent-runner
bash ops/compose.sh -f compose.yaml -f compose.agents.yaml up -d --wait agent-runner paperclip
bash ops/compose.sh -f compose.yaml -f compose.agents.yaml exec -T --user node agent-runner sh -c 'test "$(id -u)" = 10001'
chmod 600 secrets/runner_host_ed25519
bash ops/compose.sh -f compose.yaml -f compose.agents.yaml exec -T --user node agent-runner sh -eu -c '
    test "$(id -u)" = 10001
    test "$(stat -c %u:%a /run/sshd/authorized_keys)" = 0:644
    test -r /run/sshd/authorized_keys
    test ! -w /run/sshd/authorized_keys
    test ! -r /run/secrets/runner_host_key
    test ! -S /var/run/docker.sock
    test ! -e /paperclip/instances/default
    test -w /workspace
    ! getent hosts db
    curl -fsS -o /dev/null -m 15 https://opencode.ai/docs/console/go/
    ! curl --noproxy "*" -fsS -o /dev/null -m 5 https://opencode.ai/ 2>/dev/null
    test "$(curl -s -o /dev/null -w "%{http_connect}" -m 5 https://example.com/ || :)" = 403
'
runner_ip=$(bash ops/compose.sh -f compose.yaml -f compose.agents.yaml exec -T --user node paperclip \
    getent ahostsv4 agent-runner | awk 'NR == 1 { print $1 }')
test -n "$runner_ip"
known_hosts=$(mktemp)
trap 'rm -f -- "$known_hosts"' EXIT
printf '[%s]:2222 %s\n' "$runner_ip" "$(cut -d ' ' -f 1,2 secrets/runner_host_ed25519.pub)" > "$known_hosts"
runner_uid=$(ssh -F /dev/null -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=yes \
    -o UserKnownHostsFile="$known_hosts" -o IdentitiesOnly=yes -i secrets/runner_client_ed25519 \
    -p 2222 "node@$runner_ip" id -u)
test "$runner_uid" = 10001
bash ops/compose.sh -f compose.yaml -f compose.agents.yaml exec -T --user node agent-runner \
    node /opt/agent-browser/smoke.cjs
touch secrets/agents_enabled
if [[ -d apps/workshop ]] && ! bash ops/compose.sh exec -T --user node paperclip test -d /paperclip/workspaces/workshop/.git; then
    # Only the product source and reviewed instructions enter the agent workspace.
    tar -cf - apps/workshop paperclip AGENTS.md |
        bash ops/compose.sh exec -T --user node paperclip sh -c '
            mkdir -p /paperclip/workspaces/workshop
            cd /paperclip/workspaces/workshop
            tar -xf -
            git init -q
            git add .
            git -c user.name="Null Current" -c user.email="null-current@localhost" commit -qm "Workshop starting point"
        '
fi
curl -fsS http://127.0.0.1:3100/api/health
printf '\nRunner isolation and SSH login checks passed.\n'
