#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
umask 077

usage() {
    printf '%s\n' 'Usage: bash ops/backup.sh <GPG recipient fingerprint> [output.gpg]' >&2
    exit 2
}

[[ $# -ge 1 && $# -le 2 ]] || usage
recipient=$1
output=${2:-backup/null-current-$(date -u +%Y%m%dT%H%M%SZ).tar.gpg}
[[ ! -e "$output" ]] || usage
gpg --batch --list-keys "$recipient" >/dev/null

compose() { bash ops/compose.sh "$@"; }
# Acquire sudo before using Docker in a pipeline with redirected stdin.
compose ps >/dev/null
work=$(mktemp -d backup/snapshot.XXXXXXXX)
active=$(compose --profile mail --profile edge ps --services --status running)
restart_services=()
for service in paperclip proxy tunnel bridge; do
    if grep -qx "$service" <<< "$active"; then
        restart_services+=("$service")
    fi
done

partial="${output}.partial"
cleanup() {
    local result=$?
    if [[ ${#restart_services[@]} -gt 0 ]]; then
        compose --profile mail --profile edge start "${restart_services[@]}" || result=1
    fi
    rm -f -- "$work"/{postgres.dump,paperclip.tar,queue.sqlite,release.txt} "$partial"
    rmdir -- "$work" || result=1
    exit "$result"
}
trap cleanup EXIT
if [[ ${#restart_services[@]} -gt 0 ]]; then
    compose --profile mail --profile edge stop "${restart_services[@]}"
fi

compose exec -T db pg_dump -U paperclip -d paperclip -Fc > "$work/postgres.dump"
compose run -T --rm --no-deps --entrypoint tar paperclip -C /paperclip -cpf - . > "$work/paperclip.tar"
compose --profile mail run -T --rm --no-deps bridge snapshot
mv -- state/bridge/snapshot.sqlite "$work/queue.sqlite"
printf '%s\n' 'Null Current backup v1 · Paperclip 2026.1106.0 · PostgreSQL 17' > "$work/release.txt"
tar -cf - -C "$work" postgres.dump paperclip.tar queue.sqlite release.txt \
    -C "$(pwd)" .env secrets compose.yaml Dockerfile apps bridge ceo.md infra ops tests README.md .env.example .gitignore .gitattributes .dockerignore .github |
    gpg --batch --trust-model always --recipient "$recipient" --encrypt --output "$partial"
mv -- "$partial" "$output"
printf 'Backup written to %s\n' "$output"
