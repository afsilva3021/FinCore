"""Caso de uso do endpoint de saúde."""

import logging

from django.db import connection

logger = logging.getLogger(__name__)


def database_is_ready() -> bool:
    """Retorna se o PostgreSQL aceita uma consulta simples."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as exc:
        logger.warning("Falha na verificação de saúde do banco (%s)", type(exc).__name__)
        return False
    return True
