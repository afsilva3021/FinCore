"""Rotas: Membros e perfis de acesso."""

from urllib.parse import urlencode

from django.http import HttpRequest, HttpResponse
from django.urls import path
from django.views.decorators.http import require_http_methods, require_POST

from fincore.application.members import (
    add_member,
    can_manage_members,
    change_member_role,
    set_member_active,
)
from fincore.infrastructure.models import Membership, User
from fincore.presentation.web import (
    _current_user,
    _forbidden,
    _form_data,
    _form_uuid,
    _redirect,
    _render_members,
    _valid_csrf,
)


def _owner(request: HttpRequest) -> tuple[User, Membership] | HttpResponse:
    current = _current_user(request)
    if current is None:
        return _redirect("/login")
    if not can_manage_members(current[1].role):
        return _forbidden(request, current, "Só proprietários gerenciam membros.")
    return current


@require_http_methods(["GET", "POST"])
def members_endpoint(request: HttpRequest) -> HttpResponse:
    current = _owner(request)
    if isinstance(current, HttpResponse):
        return current
    organization = current[1].organization
    if request.method == "GET":
        return _render_members(
            request, current, organization, message=request.GET.get("message", None)
        )
    form = _form_data(request)
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/members")
    try:
        add_member(
            organization,
            form.get("full_name", ""),
            form.get("email", ""),
            form.get("password", ""),
            form.get("role", ""),
        )
    except ValueError as exc:
        filled = {key: form.get(key, "") for key in ("full_name", "email", "role")}
        return _render_members(
            request, current, organization, error=str(exc), form=filled, status=400
        )
    return _redirect(f"/members?{urlencode({'message': 'Membro adicionado.'})}")


@require_POST
def update_member_page(request: HttpRequest, membership_id: str) -> HttpResponse:
    current = _owner(request)
    if isinstance(current, HttpResponse):
        return current
    form = _form_data(request)
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/members")
    organization = current[1].organization
    try:
        target = _form_uuid(
            {"id": membership_id},
            "id",
            "Membro não encontrado nesta organização.",
        )
        action = form.get("action", "")
        if action == "role":
            change_member_role(organization, target, form.get("role", ""))
            message = "Perfil atualizado."
        elif action in {"deactivate", "activate"}:
            set_member_active(organization, target, action == "activate")
            message = "Acesso desativado." if action == "deactivate" else "Acesso reativado."
        else:
            raise ValueError("Ação inválida.")
    except ValueError as exc:
        return _render_members(request, current, organization, error=str(exc), status=400)
    return _redirect(f"/members?{urlencode({'message': message})}")


urlpatterns = [
    path("members", members_endpoint),
    path("members/<str:membership_id>", update_member_page),
]
