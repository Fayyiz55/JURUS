#!/bin/bash
set -euo pipefail

BACKUP_DIR="/var/backups/healthportal"
RETENTION_DAYS=30
PASSPHRASE_FILE=MASKED
LOG_FILE="/var/log/healthportal/backup.log"
DB_NAME="healthportal"
TIMESTAMP=$(date +%Y-%m-%d_%H%M%S)

mkdir -p "$(dirname "$LOG_FILE")"
exec >> "$LOG_FILE" 2>&1

echo "===================================================="
echo "[$(date '+%Y-%m-%d %H:%M:%S')] Backup started"

[ -f "$PASSPHRASE_FILE" ] || { echo "ERROR: Passphrase missing"; exit 1; }
systemctl is-active --quiet postgresql || { echo "ERROR: PostgreSQL down"; exit 1; }

START=$(date +%s)
BACKUP_FILE="$BACKUP_DIR/healthportal-${TIMESTAMP}.sql.gz.gpg"

echo "[$(date '+%H:%M:%S')] Dumping database $DB_NAME..."

sudo -u postgres pg_dump --format=plain --no-owner --no-privileges --clean --if-exists "$DB_NAME" \
  | gzip \
  | gpg --batch --yes --symmetric --cipher-algo AES256 \
        --passphrase-file "$PASSPHRASE_FILE" \
        --output "$BACKUP_FILE"

SIZE=$(stat -c %s "$BACKUP_FILE")
echo "[$(date '+%H:%M:%S')] Backup complete: $BACKUP_FILE ($SIZE bytes)"

echo "[$(date '+%H:%M:%S')] Verifying integrity..."
if gpg --batch --yes --decrypt --passphrase-file "$PASSPHRASE_FILE" "$BACKUP_FILE" 2>/dev/null \
   | gunzip 2>/dev/null \
   | head -20 \
   | grep -q "PostgreSQL database dump"; then
    echo "[$(date '+%H:%M:%S')] Integrity check: PASS"
else
    echo "[$(date '+%H:%M:%S')] WARNING: Integrity check failed"
fi

chmod 600 "$BACKUP_FILE"
chown root:root "$BACKUP_FILE"

echo "[$(date '+%H:%M:%S')] Pruning backups older than ${RETENTION_DAYS} days..."
find "$BACKUP_DIR" -name 'healthportal-*.sql.gz.gpg' -mtime +$RETENTION_DAYS -delete -print || true

END=$(date +%s)
DURATION=$((END - START))
echo "[$(date '+%H:%M:%S')] Backup completed in ${DURATION} seconds"
echo ""
