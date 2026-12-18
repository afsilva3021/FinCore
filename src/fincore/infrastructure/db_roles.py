"""Usuário de banco com privilégio mínimo para a aplicação.

A aplicação em execução não precisa criar, alterar ou apagar tabelas: só ler e gravar
dados. Por isso o container da aplicação se conecta com um usuário restrito, e somente
o passo de migração usa o usuário dono do schema. Se a aplicação for comprometida, o
invasor não consegue apagar tabelas, alterar o schema nem criar outros usuários.
"""

import os
import re

import psycopg

ROLE_NAME_PATTERN = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def validate_role_settings(role: str, password: str, owner: str) -> None:
    if not ROLE_NAME_PATTERN.match(role):
        raise ValueError("APP_DB_USER deve ter só letras minúsculas, números e _.")
    if role == owner:
        raise ValueError("APP_DB_USER deve ser diferente do usuário dono do banco.")
    if len(password) < 16:
        raise ValueError("APP_DB_PASSWORD deve ter pelo menos 16 caracteres.")


def ensure_app_role(dsn: str, role: str, password: str) -> None:
    """Cria/atualiza o usuário da aplicação e concede apenas DML no schema public.

    Idempotente: pode rodar a cada deploy, logo depois das migrations, inclusive em
    bancos que já existiam antes desta configuração.
    """
    with psycopg.connect(dsn) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT current_user, current_database()")
        row = cursor.fetchone()
        assert row is not None
        owner, database = row
        validate_role_settings(role, password, owner)

        cursor.execute("SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = %s)", (role,))
        exists_row = cursor.fetchone()
        verb = "ALTER" if exists_row and exists_row[0] else "CREATE"

        # DDL não aceita parâmetros; format(%I, %L) faz o escape no próprio PostgreSQL.
        cursor.execute(
            "SELECT format('%%s ROLE %%I LOGIN PASSWORD %%L NOSUPERUSER NOCREATEDB "
            "NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS', %s::text, %s::text, %s::text)",
            (verb, role, password),
        )
        stmt_row = cursor.fetchone()
        assert stmt_row is not None
        cursor.execute(stmt_row[0])

        cursor.execute(
            "SELECT quote_ident(%s::text), quote_ident(%s::text), quote_ident(%s::text)",
            (database, role, owner),
        )
        quoted = cursor.fetchone()
        assert quoted is not None
        names = {"db": quoted[0], "role": quoted[1], "owner": quoted[2]}

        grants = [
            "REVOKE ALL ON DATABASE {db} FROM PUBLIC",
            "GRANT CONNECT, TEMPORARY ON DATABASE {db} TO {role}",
            "REVOKE CREATE ON SCHEMA public FROM PUBLIC",
            "GRANT USAGE ON SCHEMA public TO {role}",
            "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {role}",
            "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {role}",
            "ALTER DEFAULT PRIVILEGES FOR ROLE {owner} IN SCHEMA public "
            "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {role}",
            "ALTER DEFAULT PRIVILEGES FOR ROLE {owner} IN SCHEMA public "
            "GRANT USAGE, SELECT ON SEQUENCES TO {role}",
        ]
        for grant in grants:
            cursor.execute(grant.format(**names))

        # O histórico de migrations só é tocado pelo passo de migração.
        cursor.execute("SELECT to_regclass('public.django_migrations')")
        mig_row = cursor.fetchone()
        if mig_row and mig_row[0]:
            cursor.execute(
                "REVOKE ALL ON TABLE public.django_migrations FROM {role}".format(**names)
            )


def settings_from_env() -> tuple[str, str]:
    role = os.getenv("APP_DB_USER", "")
    password = os.getenv("APP_DB_PASSWORD", "")
    if not role or not password:
        raise SystemExit("Defina APP_DB_USER e APP_DB_PASSWORD para o usuário da aplicação.")
    return role, password
