#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
umask 077

if [[ $# -ne 1 ]]; then
    printf '%s\n' 'Usage: bash ops/backup.sh <GPG recipient fingerprint>' >&2
    exit 2
fi
gpg --batch --list-keys "$1" >/dev/null
test -s .env
test -s secrets/postgres_password
revision=$(git rev-parse HEAD)
mkdir -p backup
exec 9>backup/.lock
flock -n 9 || { printf '%s\n' 'A backup is already running.' >&2; exit 1; }
compose() { bash ops/compose.sh --profile mail --profile edge "$@"; }
running=$(compose ps --services --status running)
work=$(mktemp -d backup/.snapshot.XXXXXXXX)
services=()
for service in bridge paperclip; do
    if grep -Fxq "$service" <<< "$running"; then
        services+=("$service")
    fi
done
cleanup() {
    local result=$?
    if ((${#services[@]})); then
        compose start "${services[@]}" || result=1
    fi
    rm -rf -- "$work"
    exit "$result"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if ((${#services[@]})); then
    compose stop "${services[@]}"
fi
compose exec -T db pg_dump -U paperclip -d paperclip -Fc > "$work/postgres.dump"
compose run -T --rm --no-deps --entrypoint tar paperclip -C /paperclip -cpf - . > "$work/paperclip.tar"
members=(postgres.dump paperclip.tar git-revision .env secrets)
if [[ -f state/bridge/queue.sqlite ]]; then
    python3 - "$work/queue.sqlite" <<'PY'
import sqlite3
import sys

with sqlite3.connect("file:state/bridge/queue.sqlite?mode=ro", uri=True) as source:
    with sqlite3.connect(sys.argv[1]) as target:
        source.backup(target)
        target.execute("PRAGMA journal_mode=DELETE")
PY
    members+=(queue.sqlite)
fi
if ((${#services[@]})); then
    compose start "${services[@]}"
    services=()
fi

printf '%s\n' "$revision" > "$work/git-revision"
cp -p -- .env "$work/"
cp -Rp -- secrets "$work/"
output=backup/null-current-$(date -u +%Y%m%dT%H%M%SZ).tar.gpg
tar -cf - -C "$work" "${members[@]}" |
    gpg --batch --trust-model always --recipient "$1" --encrypt --output "$work/snapshot.gpg"
ln -T -- "$work/snapshot.gpg" "$output"
printf 'Backup written to %s\n' "$output"
