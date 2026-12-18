"""Configuração da aplicação Django para a camada de infraestrutura (ORM e migrations)."""

from django.apps import AppConfig


class InfrastructureConfig(AppConfig):
    name = "fincore.infrastructure"
    label = "fincore_infra"
    verbose_name = "FinCore Infrastructure"
    default_auto_field = "django.db.models.BigAutoField"
