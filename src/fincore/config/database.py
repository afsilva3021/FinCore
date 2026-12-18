"""Configuração de banco de dados Django a partir de DATABASE_URL ou variáveis POSTGRES_*."""

from urllib.parse import unquote, urlparse

from fincore.config.settings import settings


def parse_database_config(url: str | None = None) -> dict[str, object]:
    """Converte uma URL postgres:// em dicionário DATABASES['default'] do Django."""
    raw = url or settings.database_url
    parsed = urlparse(raw)
    if parsed.scheme not in {"postgres", "postgresql"}:
        raise ValueError(f"Esquema de banco não suportado: {parsed.scheme!r}")
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(parsed.path.lstrip("/")),
        "USER": unquote(parsed.username or ""),
        "PASSWORD": unquote(parsed.password or ""),
        "HOST": parsed.hostname or "127.0.0.1",
        "PORT": str(parsed.port or 5432),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    }
