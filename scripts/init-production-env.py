#!/usr/bin/env python3
"""Gera o .env de produção da VPS com segredos aleatórios.

Uso (na VPS, dentro do repositório):
    python3 scripts/init-production-env.py --domain financeiro.exemplo.com.br \
        --email ti@exemplo.com.br

Não sobrescreve um .env existente. Os segredos não são exibidos; guarde uma cópia do .env
num cofre de senhas, porque sem ele os backups não são restauráveis com as mesmas senhas.
"""

import argparse
import os
import re
import secrets
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = re.compile(r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

TEMPLATE = """\
# .env de PRODUÇÃO gerado por scripts/init-production-env.py em {generated}.
# Nunca faça commit deste arquivo. Guarde uma cópia num cofre de senhas.
# Trocar AUTH_SECRET encerra todas as sessões; trocar senhas de banco exige ALTER ROLE.

# Faz `docker compose ...` usar sempre a configuração de produção (Caddy + HTTPS).
COMPOSE_FILE=compose.yaml:compose.prod.yaml

# Domínio público (registro DNS A/AAAA apontando para a VPS) e e-mail do Let's Encrypt.
DOMAIN={domain}
ACME_EMAIL={email}

LOG_LEVEL=INFO
AUTH_SECRET={auth_secret}
# Cadastro público de organizações. Mantenha false; crie o proprietário com
# docker compose exec app fincore-create-owner
ALLOW_REGISTRATION=false

# Banco: usuário dono (só o serviço migrate) e usuário restrito da aplicação (sem DDL).
POSTGRES_USER=fincore
POSTGRES_PASSWORD={postgres_password}
POSTGRES_DB=fincore
APP_DB_USER=fincore_app
APP_DB_PASSWORD={app_db_password}

# Backups de scripts/backup.sh (caminho relativo ao repositório ou absoluto) e retenção
# em dias; 0 mantém todos.
BACKUP_DIR=backups
BACKUP_KEEP_DAYS=30
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--domain", required=True, help="ex.: financeiro.exemplo.com.br")
    parser.add_argument("--email", required=True, help="e-mail para avisos do Let's Encrypt")
    parser.add_argument("--output", default=str(ROOT / ".env"), help=argparse.SUPPRESS)
    args = parser.parse_args()

    domain = args.domain.strip().lower()
    email = args.email.strip()
    if not DOMAIN.match(domain):
        sys.exit(f"Domínio inválido: {domain!r}. Use só o nome, sem https:// nem barra.")
    if not EMAIL.match(email):
        sys.exit(f"E-mail inválido: {email!r}.")
    output = Path(args.output)
    if output.exists():
        sys.exit(f"{output} já existe; não vou sobrescrever segredos em uso.")

    content = TEMPLATE.format(
        generated=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        domain=domain,
        email=email,
        auth_secret=secrets.token_urlsafe(48),
        postgres_password=secrets.token_urlsafe(32),
        app_db_password=secrets.token_urlsafe(32),
    )
    descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(content)
    print(f"{output} criado (permissão 600) para https://{domain}.")
    print("Próximo passo: docker compose up -d --build   (guia: docs/deploy.md)")


if __name__ == "__main__":
    main()
