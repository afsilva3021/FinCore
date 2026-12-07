#!/bin/sh
# Backup lógico do PostgreSQL do FinCore (pg_dump, formato custom), verificado com
# pg_restore --list antes de ser aceito. Só lê o banco; não para a aplicação.
#
#   ./scripts/backup.sh                # usa BACKUP_DIR e BACKUP_KEEP_DAYS do .env
#
# Agendamento diário (crontab -e do usuário que roda o Docker):
#   30 3 * * * cd /caminho/FinCore && ./scripts/backup.sh >> backups/backup.log 2>&1
#
# Copie os arquivos para fora da VPS (outro servidor, storage de objetos): um backup que
# só existe no mesmo disco não protege contra perda do servidor. Restauração: docs/deploy.md.
set -eu
cd "$(dirname "$0")/.."

env_value() {
    [ -f .env ] && sed -n "s/^$1=//p" .env | tail -n 1
}

dir=${BACKUP_DIR:-$(env_value BACKUP_DIR)}
dir=${dir:-backups}
keep=${BACKUP_KEEP_DAYS:-$(env_value BACKUP_KEEP_DAYS)}
keep=${keep:-30}
case "$keep" in *[!0-9]*) echo "BACKUP_KEEP_DAYS inválido: $keep" >&2; exit 1 ;; esac

umask 077
mkdir -p "$dir"
target="$dir/fincore-$(date -u +%Y%m%dT%H%M%SZ).dump"
partial="$target.partial"
trap 'rm -f "$partial"' EXIT

docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' > "$partial"
docker compose exec -T db pg_restore --list < "$partial" > /dev/null
mv "$partial" "$target"
echo "$(date -u +%FT%TZ) backup ok: $target ($(du -h "$target" | cut -f1))"

# Retenção: apaga só dumps deste script mais antigos que BACKUP_KEEP_DAYS (0 = manter todos).
if [ "$keep" -gt 0 ]; then
    find "$dir" -maxdepth 1 -type f -name 'fincore-*.dump' -mtime +"$keep" -print -delete
fi
