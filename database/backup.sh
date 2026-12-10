#!/bin/sh
# Sao lưu database hằng ngày bằng pg_dump, giữ lại KEEP bản mới nhất.
set -eu
cd "$(dirname "$0")"
. ./.env
KEEP="${KEEP:-7}"
OUT_DIR="${BACKUP_DIR:-./backups}"
mkdir -p "$OUT_DIR"
FILE="$OUT_DIR/${POSTGRES_DB}_$(date +%Y%m%d_%H%M%S).sql.gz"
docker compose exec -T db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner | gzip > "$FILE"
echo "Backup written: $FILE"
ls -1t "$OUT_DIR"/*.sql.gz | tail -n +"$((KEEP + 1))" | xargs -r rm -f
