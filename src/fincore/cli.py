"""Comandos operacionais do FinCore."""

import getpass
import os
import sys

import django

from fincore.config.settings import settings
from fincore.infrastructure.db_roles import ensure_app_role, settings_from_env


def _setup_django() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fincore.config.django_settings")
    django.setup()


def backfill_accounting_main() -> None:
    _setup_django()
    from fincore.application.finance import backfill_settled_movement_journals

    created = backfill_settled_movement_journals()
    print(f"Lançamentos contábeis criados para {created} movimentação(ões) liquidadas.")


def setup_app_db_role_main() -> None:
    """Cria/atualiza o usuário restrito da aplicação. Roda com o usuário dono do banco."""
    role, password = settings_from_env()
    ensure_app_role(settings.database_url, role, password)
    print(f"Usuário de banco da aplicação '{role}' pronto (somente leitura/escrita de dados).")


def seed_demo_main() -> None:
    """Cria a organização de demonstração. Nunca use em banco com dados reais."""
    if os.getenv("FINCORE_ALLOW_DEMO_SEED") != "1":
        raise SystemExit(
            "Dados de demonstração são só para desenvolvimento/demo. "
            "Defina FINCORE_ALLOW_DEMO_SEED=1 para confirmar."
        )
    _setup_django()
    from fincore.application.demo_seed import DEMO_PASSWORD, VIEWER_EMAIL, seed_demo

    try:
        email = seed_demo()
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print(f"Organização fictícia criada. Login: {email} / {DEMO_PASSWORD}")
    print(f"Perfil somente leitura: {VIEWER_EMAIL} / {DEMO_PASSWORD}")


def create_owner_main() -> None:
    """Cria uma organização e seu proprietário pelo terminal (cadastro público desligado).

    A senha é lida sem eco e nunca aparece em argumentos, variáveis ou logs.
    """
    if not sys.stdin.isatty():
        raise SystemExit(
            "Rode em um terminal interativo: docker compose exec app fincore-create-owner"
        )
    full_name = input("Nome completo: ").strip()
    email = input("E-mail: ").strip().lower()
    organization = input("Organização: ").strip()
    password = getpass.getpass("Senha: ")
    if getpass.getpass("Confirme a senha: ") != password:
        raise SystemExit("A confirmação de senha não confere.")
    _setup_django()
    from django.db import IntegrityError

    from fincore.application.identity import register_user

    try:
        register_user(full_name, email, password, organization)
    except IntegrityError:
        raise SystemExit("Este e-mail já está cadastrado.") from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print(f"Proprietário {email} criado. Entre pela página /login.")
