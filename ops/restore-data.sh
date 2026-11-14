#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
umask 077
[[ -s postgres.dump && -s paperclip.tar && -s queue.sqlite ]]
grep -Eq '^COMPOSE_PROJECT_NAME=[a-z0-9][a-z0-9_-]+$' .env ||
    { printf '%s\n' 'Set COMPOSE_PROJECT_NAME explicitly in .env.' >&2; exit 1; }
grep -qx 'NC_AUTO_REPLY=0' .env
compose() { bash ops/compose.sh "$@"; }
if [[ -n "$(compose --profile mail --profile edge ps --all --quiet)" ]]; then
    printf '%s\n' 'Restore requires an unused Compose project name.' >&2
    exit 1
fi
project=$(sed -n 's/^COMPOSE_PROJECT_NAME=//p' .env)
if docker info >/dev/null 2>&1; then
    volume_names=$(docker volume ls --filter "label=com.docker.compose.project=$project" --quiet)
else
    volume_names=$(sudo docker volume ls --filter "label=com.docker.compose.project=$project" --quiet)
fi
if [[ -n "$volume_names" ]]; then
    printf '%s\n' 'Restore requires a project with unused volumes.' >&2
    exit 1
fi

bash ops/init.sh
mv -- queue.sqlite state/bridge/queue.sqlite
python3 - <<'PY'
import sqlite3
with sqlite3.connect("state/bridge/queue.sqlite") as db:
    if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
        raise SystemExit("SQLite integrity check failed")
    db.execute("INSERT OR REPLACE INTO settings VALUES ('paused', '1')")
    db.execute("DELETE FROM settings WHERE key='last_poll'")
PY
compose up -d --wait db
compose exec -T db pg_restore --exit-on-error --single-transaction -U paperclip -d paperclip < postgres.dump
compose run -T --rm --no-deps --entrypoint tar paperclip -C /paperclip -xpf - < paperclip.tar
compose up -d --wait paperclip proxy
printf '%s\n' 'Restore verified at container startup. Outbound mail is disabled and the bridge is paused.'
printf '%s\n' 'After inspecting the restored Office, remove the plaintext postgres.dump and paperclip.tar.'
