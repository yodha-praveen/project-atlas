#!/usr/bin/env bash
set -euo pipefail

# Automated daily PostgreSQL backup script for KinetRole (Docker Compose).
# Usage:
#   chmod +x scripts/backup_postgres.sh
#   ./scripts/backup_postgres.sh
#
# Cron example (daily at 02:30 UTC):
#   30 2 * * * cd /home/ubuntu/project-atlas && ./scripts/backup_postgres.sh >> /home/ubuntu/kinetrole-backup.log 2>&1

BACKUP_DIR="${BACKUP_DIR:-./backups/postgres}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
POSTGRES_USER="${POSTGRES_USER:-atlas}"
POSTGRES_DB="${POSTGRES_DB:-atlas}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${BACKUP_DIR}/kinetrole_${POSTGRES_DB}_${TIMESTAMP}.sql.gz"
TMP_FILE="${OUT_FILE}.tmp"

mkdir -p "${BACKUP_DIR}"

echo "[$(date -u +%FT%TZ)] Starting PostgreSQL backup for database '${POSTGRES_DB}'..."
docker compose exec -T db pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" --clean --if-exists | gzip -9 > "${TMP_FILE}"

# Verify archive integrity before rotating
gzip -t "${TMP_FILE}"
mv "${TMP_FILE}" "${OUT_FILE}"

SIZE_BYTES="$(wc -c < "${OUT_FILE}")"
echo "[$(date -u +%FT%TZ)] Backup saved: ${OUT_FILE} (${SIZE_BYTES} bytes)"

# Delete backups older than RETENTION_DAYS
find "${BACKUP_DIR}" -type f -name "kinetrole_${POSTGRES_DB}_*.sql.gz" -mtime +"${RETENTION_DAYS}" -print -delete
echo "[$(date -u +%FT%TZ)] Rotation complete (retention: ${RETENTION_DAYS} days)."
