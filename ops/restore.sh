#!/usr/bin/env bash
set -euo pipefail
umask 077

if [[ $# -ne 1 ]]; then
    printf '%s\n' 'Usage: bash ops/restore.sh <encrypted backup>' >&2
    exit 2
fi
archive=$(realpath -e -- "$1")
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if [[ -e .env || -e secrets || -e state ]]; then
    printf '%s\n' 'Restore into a clean clone on a fresh Docker host.' >&2
    exit 1
fi

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
# Only restore a backup you created and kept in trusted storage.
gpg --output "$work/archive.tar" --decrypt "$archive"
tar --no-same-owner -xf "$work/archive.tar" -C "$work"
rm -- "$work/archive.tar"
test -s "$work/postgres.dump"
test -s "$work/paperclip.tar"
test -s "$work/.env"
test -s "$work/secrets/postgres_password"
if [[ -f "$work/git-revision" ]] && [[ $(cat "$work/git-revision") != "$(git rev-parse HEAD)" ]]; then
    printf 'Check out %s and retry.\n' "$(cat "$work/git-revision")" >&2
    exit 1
fi

sed -i '/^\(NC_UID\|NC_GID\|NC_AUTO_REPLY\)=/d' "$work/.env"
printf '\nNC_UID=%s\nNC_GID=%s\nNC_AUTO_REPLY=0\n' "$(id -u)" "$(id -g)" >> "$work/.env"
compose() { bash ops/compose.sh "$@"; }
project=$(compose --env-file "$work/.env" config --format json | python3 -c 'import json, sys; print(json.load(sys.stdin)["name"])')
docker_cmd=(docker)
docker info >/dev/null 2>&1 || docker_cmd=(sudo docker)
volumes=$("${docker_cmd[@]}" volume ls --filter "label=com.docker.compose.project=$project" --quiet)
containers=$(compose --env-file "$work/.env" --profile mail --profile edge ps --all --quiet)
if [[ -n "$volumes$containers" ]]; then
    printf '%s\n' 'Existing Docker data found. Restore on a fresh Docker host.' >&2
    exit 1
fi

if [[ -f "$work/queue.sqlite" ]]; then
    python3 - "$work/queue.sqlite" <<'PY'
import sqlite3
import sys

with sqlite3.connect(sys.argv[1]) as db:
    if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
        raise SystemExit("Invalid SQLite queue")
    db.execute("INSERT OR REPLACE INTO settings VALUES ('paused', '1')")
    db.execute("DELETE FROM settings WHERE key = 'last_poll'")
PY
fi
cp -p -- "$work/.env" .env
cp -Rp -- "$work/secrets" secrets
bash ops/init.sh
if [[ -f "$work/queue.sqlite" ]]; then
    install -m 600 -- "$work/queue.sqlite" state/bridge/queue.sqlite
fi
compose up -d --wait db
compose exec -T db pg_restore --exit-on-error --single-transaction -U paperclip -d paperclip < "$work/postgres.dump"
compose run -T --rm --no-deps --entrypoint tar paperclip -C /paperclip -xpf - < "$work/paperclip.tar"
compose up -d --wait proxy
printf '%s\n' 'Office restored locally. Stop the old tunnel before running bash ops/up.sh here.'
