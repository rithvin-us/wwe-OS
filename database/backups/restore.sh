#!/usr/bin/env sh
# Restore a backup into a database. Used for the quarterly restore drill and
# for a real recovery.
#
#   restore.sh <file.dump> <target-database-url>
#
# The target must be an empty scratch database for a drill. Restoring over the
# live database needs RESTORE_INTO_LIVE=yes, on purpose: it replaces data.
# After restoring, it prints row counts for key tables so the drill can be
# compared against the live system.
set -eu

FILE="${1:?usage: restore.sh <file.dump> <target-database-url>}"
TARGET="${2:?usage: restore.sh <file.dump> <target-database-url>}"

if [ "$TARGET" = "${DATABASE_URL:-}" ] && [ "${RESTORE_INTO_LIVE:-}" != "yes" ]; then
    echo "refusing: target is DATABASE_URL (the live database)." >&2
    echo "set RESTORE_INTO_LIVE=yes only for a real recovery." >&2
    exit 2
fi

pg_restore --list "$FILE" >/dev/null
pg_restore --clean --if-exists --no-owner --no-privileges --dbname="$TARGET" "$FILE"

echo "restored $FILE. Row counts:"
for table in tenancy_tenant users_user finance_invoice purchase_bill hr_employee assets_delivery_challan; do
    count="$(psql "$TARGET" -tAc "SELECT count(*) FROM $table" 2>/dev/null || echo "missing")"
    printf '  %-28s %s\n' "$table" "$count"
done
