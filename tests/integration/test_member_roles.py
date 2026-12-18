import os
from uuid import uuid4

import pytest
from http_testing import AppTestClient
from inertia_testing import inertia_page, inertia_props

from fincore.application.identity import register_user
from fincore.application.members import add_member, change_member_role, set_member_active
from fincore.infrastructure.models import FinancialAccount, Membership, User
from fincore.presentation.web import COOKIE_AUTH, COOKIE_CSRF, csrf_serializer, serializer

pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="Configure DATABASE_URL para o PostgreSQL de teste isolado.",
)

PASSWORD = "Cavalo-Bateria-42"
FORM = "application/x-www-form-urlencoded"


def _organization_with_owner():
    owner = register_user(
        "Dona Perfis", f"perfis-{uuid4().hex}@example.test", PASSWORD, "Org Perfis"
    )
    membership = Membership.objects.get(user=owner)
    return owner, membership, membership.organization


def _headers(user: User, membership: Membership) -> tuple[dict[str, str], str]:
    token = uuid4().hex
    session = serializer.dumps(
        {"uid": str(user.id), "org": str(membership.organization_id), "sv": user.session_version}
    )
    cookie = f"{COOKIE_AUTH}={session}; {COOKIE_CSRF}={csrf_serializer.dumps(token)}"
    return {"cookie": cookie, "content-type": FORM}, token


def test_viewer_can_read_but_every_write_is_refused() -> None:
    _, _, organization = _organization_with_owner()
    viewer_membership = add_member(
        organization, "Leitor", f"leitor-{uuid4().hex}@example.test", PASSWORD, "viewer"
    )
    viewer = viewer_membership.user
    headers, token = _headers(viewer, viewer_membership)
    client = AppTestClient()

    page = client.get("/accounts", headers=headers)
    assert page.status_code == 200
    auth = inertia_props(page)["auth"]
    assert auth["can_write"] is False
    assert auth["role_label"] == "Somente leitura"
    assert 'class="app-body is-readonly"' in page.text

    body = f"csrf={token}&name=Bloqueada&account_type=cash&opening_balance=0"
    html = client.post("/accounts", headers=headers, body=body)
    assert html.status_code == 403
    assert inertia_page(html)["component"] == "Forbidden"
    api = client.post(
        "/api/v1/accounts",
        headers={**headers, "content-type": "application/json", "x-csrf-token": token},
        body='{"name": "Bloqueada API", "account_type": "cash"}',
    )
    assert api.status_code == 403
    assert '"forbidden"' in api.text
    assert not FinancialAccount.objects.filter(
        organization=organization, name__startswith="Bloqueada"
    ).exists()


def test_finance_profile_writes_but_cannot_manage_members() -> None:
    _, _, organization = _organization_with_owner()
    member = add_member(
        organization, "Analista", f"analista-{uuid4().hex}@example.test", PASSWORD, "finance"
    )
    headers, token = _headers(member.user, member)
    client = AppTestClient()

    body = f"csrf={token}&name=Caixa+Financeiro&account_type=cash&opening_balance=0"
    created = client.post("/accounts", headers=headers, body=body)
    assert created.status_code == 303
    members = client.get("/members", headers=headers)
    assert members.status_code == 403
    assert inertia_props(members)["message"] == "Só proprietários gerenciam membros."
    assert inertia_props(members)["auth"]["can_manage_members"] is False


def test_owner_adds_member_through_the_page() -> None:
    owner, membership, organization = _organization_with_owner()
    headers, token = _headers(owner, membership)
    email = f"novo-{uuid4().hex}@example.test"
    body = f"csrf={token}&full_name=Nova+Pessoa&email={email}&password={PASSWORD}&role=viewer"
    response = AppTestClient().post("/members", headers=headers, body=body)
    assert response.status_code == 303
    assert Membership.objects.filter(
        organization=organization, user__email=email, role="viewer"
    ).exists()


def test_last_active_owner_cannot_be_demoted_or_deactivated() -> None:
    _, membership, organization = _organization_with_owner()
    with pytest.raises(ValueError, match="pelo menos um proprietário"):
        change_member_role(organization, membership.id, "viewer")
    with pytest.raises(ValueError, match="pelo menos um proprietário"):
        set_member_active(organization, membership.id, False)

    second = add_member(
        organization, "Sócia", f"socia-{uuid4().hex}@example.test", PASSWORD, "owner"
    )
    change_member_role(organization, membership.id, "finance")
    assert (Membership.objects.get(id=membership.id)).role == "finance"
    assert (Membership.objects.get(id=second.id)).role == "owner"


def test_members_of_another_organization_cannot_be_changed() -> None:
    _, _, organization = _organization_with_owner()
    _, other_membership, _ = _organization_with_owner()
    with pytest.raises(ValueError, match="não encontrado"):
        change_member_role(organization, other_membership.id, "viewer")
