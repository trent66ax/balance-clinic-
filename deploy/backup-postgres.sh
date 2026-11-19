#!/usr/bin/env bash
set -euo pipefail
umask 077

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
destination="${1:-$root/backups}"
mkdir -p -- "$destination"
temporary="$(mktemp "$destination/.balance-XXXXXX.dump")"
trap 'rm -f -- "$temporary"' EXIT

compose=(docker compose --env-file "$root/.env.postgres" -f "$root/compose.postgres.yml")
"${compose[@]}" exec -T db sh -eu -c '
    export PGPASSWORD="$APP_DB_PASSWORD"
    exec pg_dump --host 127.0.0.1 --username "$APP_DB_USER" \
        --dbname "$POSTGRES_DB" --format=custom --no-owner --no-privileges
' > "$temporary"
test -s "$temporary"
"${compose[@]}" exec -T db pg_restore --list < "$temporary" > /dev/null

backup="$destination/balance-$(date -u +%Y%m%dT%H%M%SZ)-$$.dump"
mv -- "$temporary" "$backup"
printf 'Резервная копия создана: %s\n' "$backup"
