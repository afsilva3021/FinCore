"""Agregação das rotas HTTP do Django por área funcional."""

from fincore.presentation.routes.accounting import urlpatterns as accounting_urls
from fincore.presentation.routes.api import urlpatterns as api_urls
from fincore.presentation.routes.api_titles import urlpatterns as title_api_urls
from fincore.presentation.routes.auth import urlpatterns as auth_urls
from fincore.presentation.routes.contacts import urlpatterns as contacts_urls
from fincore.presentation.routes.finance import urlpatterns as finance_urls
from fincore.presentation.routes.integrations import urlpatterns as integrations_urls
from fincore.presentation.routes.members import urlpatterns as members_urls
from fincore.presentation.routes.reconciliation import urlpatterns as reconciliation_urls
from fincore.presentation.routes.reports import urlpatterns as reports_urls

urlpatterns = [
    *auth_urls,
    *contacts_urls,
    *members_urls,
    *finance_urls,
    *accounting_urls,
    *reconciliation_urls,
    *reports_urls,
    *integrations_urls,
    *api_urls,
    *title_api_urls,
]

__all__ = ["urlpatterns"]
