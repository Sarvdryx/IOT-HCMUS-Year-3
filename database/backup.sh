#!/bin/sh
# Daily logical backup of the self-hosted database. Keeps the newest $KEEP files.
#   crontab -e   ->   0 3 * * * /path/to/smart-posture/database/backup.sh >> /var/log/posture-backup.log 2>&1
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
# Copy $FILE off this server too (rclone / scp / S3) — a backup on the same disk is not a backup.
