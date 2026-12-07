#!/usr/bin/env bash
# Backup do banco do Radar. Guarda os 8 mais recentes em ~/laias-radar/backups.
# No servidor, o cron roda toda segunda às 4h (docs/deploy.md):
#   0 4 * * 1 /home/ubuntu/laias-radar/deploy/backup.sh >> /home/ubuntu/laias-radar/backups/backup.log 2>&1
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p backups
file="backups/radar-$(date +%Y-%m-%d_%H%M).sql.gz"
trap 'rm -f "$file.tmp"' EXIT
docker compose -f compose.prod.yml exec -T db pg_dump -U laias --clean --if-exists laias_radar | gzip > "$file.tmp"
mv "$file.tmp" "$file"
ls -1t backups/radar-*.sql.gz | tail -n +9 | xargs -r rm --
echo "$(date '+%F %T') backup ok: $file ($(du -h "$file" | cut -f1))"
