"""Entrypoint WSGI do Django para o FinCore (Gunicorn / produção)."""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fincore.config.django_settings")

application = get_wsgi_application()
