#!/usr/bin/env bash
set -euo pipefail
umask 077

if [[ $# != 2 || -e "$2" ]]; then
    printf '%s\n' 'Usage: bash ops/restore.sh <encrypted backup> <new deployment directory>' >&2
    exit 2
fi

archive=$(realpath "$1")
target=$(realpath -m "$2")
parent=$(dirname -- "$target")
[[ -d "$parent" ]] || { printf '%s\n' 'The target parent directory must exist.' >&2; exit 1; }
mkdir -m 700 -- "$target"
cd -- "$target"

# Only restore archives made by this deployment and encrypted to your backup key.
gpg --decrypt "$archive" | tar -xf -
[[ -s postgres.dump && -s paperclip.tar && -s queue.sqlite && -f compose.yaml ]]
sed -i -e 's/^NC_AUTO_REPLY=.*/NC_AUTO_REPLY=0/' \
    -e "s/^NC_UID=.*/NC_UID=$(id -u)/" -e "s/^NC_GID=.*/NC_GID=$(id -g)/" .env
printf '\nRestored files to %s.\n' "$target"
printf '%s\n' 'Set a unique COMPOSE_PROJECT_NAME and PAPERCLIP_BIND_PORT in .env before restoring containers.'
printf '%s\n' 'Run bash ops/restore-data.sh from that directory. See README.md for cutover.'
