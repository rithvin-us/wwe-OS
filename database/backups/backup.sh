#!/usr/bin/env sh
# Nightly database backup, run by the scheduler container's crontab.
#
#   1. pg_dump (custom format) of BACKUP_DATABASE_URL, else DATABASE_URL.
#      Supabase: use the *session* pooler or direct URL here; the transaction
#      pooler (port 6543) cannot run pg_dump.
#   2. Upload to BACKUP_S3_BUCKET in R2/S3 if set (same STORAGE_S3_* creds).
#   3. Delete local dumps older than BACKUP_RETENTION_DAYS (default 14). Set a
#      lifecycle rule on the bucket for the remote copies.
#   4. Record the result with `manage.py backup_record` (the Backups page) and
#      ping HC_PING_BACKUP (with /fail on error) so a missed night alerts.
set -eu

DB_URL="${BACKUP_DATABASE_URL:-${DATABASE_URL:?DATABASE_URL is not set}}"
DIR="${BACKUP_DIR:-/var/backups/wwe-os}"
KEEP_DAYS="${BACKUP_RETENTION_DAYS:-14}"
STAMP="$(date +%Y-%m-%dT%H%M)"
FILE="$DIR/wwe-os-$STAMP.dump"
MANAGE="python /app/manage.py"

ping() {
    [ -n "${HC_PING_BACKUP:-}" ] && curl -fsS -m 10 "$HC_PING_BACKUP$1" >/dev/null || true
}

fail() {
    echo "backup failed: $1" >&2
    $MANAGE backup_record --kind database --status failed --message "$1" || true
    ping /fail
    exit 1
}

mkdir -p "$DIR"
ping /start

pg_dump --format=custom --no-owner --no-privileges --file="$FILE" "$DB_URL" \
    || fail "pg_dump exited with an error"
# A dump that pg_restore cannot list is not a backup.
pg_restore --list "$FILE" >/dev/null || fail "dump is not readable by pg_restore"
SIZE="$(wc -c <"$FILE" | tr -d ' ')"

LOCATION="$FILE"
if [ -n "${BACKUP_S3_BUCKET:-}" ]; then
    LOCATION="$(python /opt/backups/upload_backup.py "$FILE")" || fail "upload to $BACKUP_S3_BUCKET failed"
fi

find "$DIR" -name 'wwe-os-*.dump' -mtime +"$KEEP_DAYS" -delete

$MANAGE backup_record --kind database --status success --size-bytes "$SIZE" --location "$LOCATION"
ping ""
echo "backup ok: $LOCATION ($SIZE bytes)"
