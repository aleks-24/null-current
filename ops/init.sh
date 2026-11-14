#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
umask 077
mkdir -p secrets state/bridge backup
chmod 700 secrets state state/bridge backup

if [[ ! -f .env ]]; then
    cat > .env <<EOF
PAPERCLIP_BIND_PORT=3100
PAPERCLIP_PUBLIC_URL=http://localhost:3100
PAPERCLIP_ALLOWED_HOSTNAMES=localhost
PAPERCLIP_AUTH_DISABLE_SIGN_UP=false
NC_PROXY_LOCAL_PORT=3080
NC_PROXY_PUBLIC_HOST=office.nullcurrent.com
NC_UID=$(id -u)
NC_GID=$(id -g)
NC_START_AFTER=$(date -u +%Y-%m-%dT%H:%M:%SZ)
NC_FOUNDER_EMAIL=
NC_RESEND_INBOX_ID=
NC_COMPANY_ID=
NC_CEO_AGENT_ID=
NC_AUTO_REPLY=0
NC_DATABASE_PASSWORD=$(openssl rand -hex 32)
NC_SESSION_SECRET=$(openssl rand -hex 32)
NC_ACTION_SECRET=$(openssl rand -hex 32)
NC_MASTER_KEY=$(openssl rand -hex 32)
EOF
fi
chmod 600 .env
chmod 644 ceo.md
chmod 755 infra apps apps/office apps/office/assets
chmod 644 infra/Caddyfile apps/office/index.html apps/office/assets/*
if [[ ! -e secrets/postgres_password ]]; then
    sed -n 's/^NC_DATABASE_PASSWORD=//p' .env > secrets/postgres_password
fi
if ! cmp -s secrets/postgres_password <(sed -n 's/^NC_DATABASE_PASSWORD=//p' .env) ||
    ! grep -Eq '^[0-9a-f]{64}$' secrets/postgres_password; then
    printf '%s\n' 'Database password file and .env do not match. Restore the original deployment secrets.' >&2
    exit 1
fi
if [[ ! -s secrets/intake_code ]]; then
    openssl rand -hex 24 > secrets/intake_code
fi
touch secrets/{paperclip_token,resend_key,tunnel_token}
chmod 600 secrets/{postgres_password,intake_code,paperclip_token,resend_key,tunnel_token}
printf '%s\n' 'Local configuration and secret files are ready.'
