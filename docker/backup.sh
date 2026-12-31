#!/bin/sh
set -eu
umask 077
folder=${BACKUP_DIR:-private_samples/backups}
mkdir -p "$folder"
dest=$(mktemp "$folder/optics-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")
dc() { docker compose -f compose.yaml -f compose.postgres.yaml --profile api "$@"; }
dc exec -T postgres pg_dump -U optics_admin -d opticsflow -Fc > "$dest"
dc exec -T postgres pg_restore --list < "$dest" >/dev/null
mv "$dest" "$dest.dump"
printf '%s\n' "$dest.dump"
