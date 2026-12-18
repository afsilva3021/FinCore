"""Inicialização HTTP do FinCore com Django + Gunicorn."""

import os
import sys

from fincore.config.settings import settings, startup_problems


def main() -> None:
    problems = startup_problems(settings)
    if problems:
        raise SystemExit("Configuração insegura: " + " ".join(problems))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fincore.config.django_settings")
    workers = os.getenv("WEB_CONCURRENCY", "2")
    args = [
        "gunicorn",
        "fincore.config.wsgi:application",
        "--bind",
        f"{settings.host}:{settings.port}",
        "--workers",
        workers,
        "--log-level",
        settings.log_level.lower(),
        "--access-logfile",
        "-",
    ]
    os.execvp(sys.executable, [sys.executable, "-m", *args])
