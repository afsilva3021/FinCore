"""Configuração global dos testes Django do FinCore."""

import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fincore.config.django_settings")
django.setup()
