#!/bin/sh
# Atualiza a produção na VPS: backup, código novo, build, migrations e verificação.
#
#   ./scripts/deploy.sh
#
# Migrations são aditivas; para voltar à versão anterior, veja "Rollback" em docs/deploy.md.
set -eu
cd "$(dirname "$0")/.."

if ! grep -q '^COMPOSE_FILE=.*compose.prod.yaml' .env 2>/dev/null; then
    echo "Este script é para a VPS de produção (.env com COMPOSE_FILE=compose.yaml:compose.prod.yaml)." >&2
    exit 1
fi
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    echo "Há alterações locais em arquivos versionados; resolva antes do deploy." >&2
    git status --short --untracked-files=no >&2
    exit 1
fi

if docker compose ps --status running --services | grep -qx db; then
    ./scripts/backup.sh
fi

before=$(git rev-parse --short HEAD)
git pull --ff-only
after=$(git rev-parse --short HEAD)
echo "Versão: $before -> $after"

# Constrói a imagem, roda o migrate (para se falhar) e espera app e proxy ficarem saudáveis.
docker compose up -d --build --wait --wait-timeout 300
docker compose ps

domain=$(sed -n 's/^DOMAIN=//p' .env | tail -n 1)
curl --fail --silent --show-error --max-time 10 "https://$domain/health"
echo
echo "Deploy de $after concluído."
