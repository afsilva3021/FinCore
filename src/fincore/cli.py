"""Comandos operacionais do FinCore."""

import asyncio
import getpass
import sys

from tortoise import Tortoise

from fincore.application.finance import backfill_settled_movement_journals
from fincore.config.database import TORTOISE_ORM
from fincore.config.settings import settings
from fincore.infrastructure.db_roles import ensure_app_role, settings_from_env


async def _backfill_accounting() -> int:
    await Tortoise.init(config=TORTOISE_ORM, _enable_global_fallback=True)
    try:
        return await backfill_settled_movement_journals()
    finally:
        await Tortoise.close_connections()


def backfill_accounting_main() -> None:
    created = asyncio.run(_backfill_accounting())
    print(f"Lançamentos contábeis criados para {created} movimentação(ões) liquidadas.")


def setup_app_db_role_main() -> None:
    """Cria/atualiza o usuário restrito da aplicação. Roda com o usuário dono do banco."""
    role, password = settings_from_env()
    asyncio.run(ensure_app_role(settings.database_url, role, password))
    print(f"Usuário de banco da aplicação '{role}' pronto (somente leitura/escrita de dados).")


async def _seed_demo() -> str:
    from fincore.application.demo_seed import seed_demo

    await Tortoise.init(config=TORTOISE_ORM, _enable_global_fallback=True)
    try:
        return await seed_demo()
    finally:
        await Tortoise.close_connections()


def seed_demo_main() -> None:
    """Cria a organização de demonstração. Nunca use em banco com dados reais."""
    import os

    from fincore.application.demo_seed import DEMO_PASSWORD, VIEWER_EMAIL

    if os.getenv("FINCORE_ALLOW_DEMO_SEED") != "1":
        raise SystemExit(
            "Dados de demonstração são só para desenvolvimento/demo. "
            "Defina FINCORE_ALLOW_DEMO_SEED=1 para confirmar."
        )
    try:
        email = asyncio.run(_seed_demo())
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print(f"Organização fictícia criada. Login: {email} / {DEMO_PASSWORD}")
    print(f"Perfil somente leitura: {VIEWER_EMAIL} / {DEMO_PASSWORD}")


async def _create_owner(full_name: str, email: str, password: str, organization: str) -> None:
    from tortoise.exceptions import IntegrityError

    from fincore.application.identity import register_user

    await Tortoise.init(config=TORTOISE_ORM, _enable_global_fallback=True)
    try:
        await register_user(full_name, email, password, organization)
    except IntegrityError:
        raise ValueError("Este e-mail já está cadastrado.") from None
    finally:
        await Tortoise.close_connections()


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
    try:
        asyncio.run(_create_owner(full_name, email, password, organization))
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print(f"Proprietário {email} criado. Entre pela página /login.")
