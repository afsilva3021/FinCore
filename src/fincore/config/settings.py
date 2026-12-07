"""Leitura de configurações por variáveis de ambiente."""

import os
from dataclasses import dataclass
from ipaddress import IPv4Network, IPv6Network, ip_address, ip_network
from urllib.parse import quote

from dotenv import load_dotenv

load_dotenv()


def _database_url() -> str:
    configured_url = os.getenv("DATABASE_URL")
    if configured_url:
        return configured_url
    username = quote(os.getenv("POSTGRES_USER", "fincore"), safe="")
    password = quote(os.getenv("POSTGRES_PASSWORD", "change-me-locally"), safe="")
    host = os.getenv("POSTGRES_HOST", "127.0.0.1")
    port = os.getenv("POSTGRES_PORT", "5433")
    database = quote(os.getenv("POSTGRES_DB", "fincore"), safe="")
    return f"postgres://{username}:{password}@{host}:{port}/{database}"


DEFAULT_AUTH_SECRET = "local-development-key-change-before-deploying"
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
# Senhas de exemplo do .env.example; nunca valem em produção.
EXAMPLE_DB_PASSWORDS = frozenset({"change-me-locally", "change-me-app-locally"})


def _bool(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


def _networks(raw: str) -> tuple[IPv4Network | IPv6Network, ...]:
    """IPs ou faixas CIDR separados por vírgula; entradas inválidas impedem a inicialização."""
    return tuple(ip_network(item.strip(), strict=False) for item in raw.split(",") if item.strip())


@dataclass(frozen=True, slots=True)
class Settings:
    host: str = os.getenv("APP_HOST", "127.0.0.1")
    port: int = int(os.getenv("APP_PORT", "8080"))
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    database_url: str = _database_url()
    auth_secret: str = os.getenv("AUTH_SECRET", DEFAULT_AUTH_SECRET)
    # IPs ou faixas CIDR de proxies reversos confiáveis; só deles o X-Forwarded-For é aceito.
    trusted_proxies: tuple[IPv4Network | IPv6Network, ...] = _networks(
        os.getenv("TRUSTED_PROXIES", "")
    )
    secure_cookies: bool = _bool("SECURE_COOKIES", "false")
    # production liga as checagens de startup_problems para servidor exposto na internet.
    environment: str = os.getenv("APP_ENV", "development").strip().lower()
    # Cadastro público de organizações em /register. Em produção, crie o primeiro
    # proprietário com fincore-create-owner e mantenha desligado.
    allow_registration: bool = _bool("ALLOW_REGISTRATION", "true")
    database_password: str = os.getenv("POSTGRES_PASSWORD", "")

    def is_trusted_proxy(self, address: str | None) -> bool:
        try:
            parsed = ip_address((address or "").strip())
        except ValueError:
            return False
        return any(parsed in network for network in self.trusted_proxies)


def startup_problems(config: Settings) -> list[str]:
    """Configurações inseguras que impedem a aplicação de subir exposta na rede."""
    problems: list[str] = []
    exposed = config.host not in LOOPBACK_HOSTS
    if exposed and (config.auth_secret == DEFAULT_AUTH_SECRET or len(config.auth_secret) < 32):
        problems.append(
            "AUTH_SECRET precisa ser trocado (32+ caracteres aleatórios) quando APP_HOST "
            "não é local. Gere um com: "
            'python -c "import secrets; print(secrets.token_urlsafe(48))"'
        )
    if config.environment == "production":
        if config.auth_secret == DEFAULT_AUTH_SECRET or len(config.auth_secret) < 32:
            problems.append("APP_ENV=production exige AUTH_SECRET aleatório com 32+ caracteres.")
        if not config.secure_cookies:
            problems.append(
                "APP_ENV=production exige SECURE_COOKIES=true (aplicação atrás de HTTPS)."
            )
        if not config.trusted_proxies:
            problems.append(
                "APP_ENV=production exige TRUSTED_PROXIES com o IP/rede do proxy HTTPS; sem "
                "isso o bloqueio de login por IP veria só o IP do proxy."
            )
        if config.database_password in EXAMPLE_DB_PASSWORDS:
            problems.append("APP_ENV=production não aceita as senhas de banco do .env.example.")
    elif config.environment != "development":
        problems.append("APP_ENV deve ser development ou production.")
    return problems


settings = Settings()
