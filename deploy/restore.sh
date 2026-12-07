#!/usr/bin/env bash
# Restaura um backup: deploy/restore.sh backups/radar-AAAA-MM-DD_HHMM.sql.gz
# Atenção: substitui todo o conteúdo atual do banco.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f "${1:-}" ] || { echo "uso: deploy/restore.sh backups/arquivo.sql.gz"; exit 1; }
printf "Isso apaga o banco atual e volta para %s. Digite SIM para continuar: " "$1"
read -r ok
[ "$ok" = "SIM" ] || { echo "cancelado"; exit 1; }
docker compose -f compose.prod.yml stop app
gunzip -c "$1" | docker compose -f compose.prod.yml exec -T db psql -q -U laias -d laias_radar -v ON_ERROR_STOP=1
docker compose -f compose.prod.yml start app
echo "restaurado: $1"
