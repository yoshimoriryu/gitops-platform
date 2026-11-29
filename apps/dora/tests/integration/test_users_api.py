import pytest
from tests.conftest import auth_headers

from app.models.approval import Approval, AuditLog
from app.models.estimate import Estimate
from app.models.login_token import LoginToken


# ── Admin only ────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_list_users_admin_only(client, admin_user, pm_user, approver_user):
    res = await client.get("/users", headers=auth_headers(admin_user))
    assert res.status_code == 200
    assert len(res.json()) >= 3


@pytest.mark.asyncio
async def test_list_users_pm_forbidden(client, pm_user):
    res = await client.get("/users", headers=auth_headers(pm_user))
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_create_user(client, admin_user):
    res = await client.post("/users", json={
        "email": "new@example.com", "name": "New User", "role": "pm"
    }, headers=auth_headers(admin_user))
    assert res.status_code == 201
    assert res.json()["email"] == "new@example.com"


@pytest.mark.asyncio
async def test_create_duplicate_user(client, admin_user, pm_user):
    res = await client.post("/users", json={
        "email": pm_user.email, "name": "Dup", "role": "pm"
    }, headers=auth_headers(admin_user))
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_update_user_role(client, admin_user, pm_user):
    res = await client.patch(
        f"/users/{pm_user.id}",
        json={"role": "approver"},
        headers=auth_headers(admin_user),
    )
    assert res.status_code == 200
    assert res.json()["role"] == "approver"


@pytest.mark.asyncio
async def test_delete_user(client, admin_user, pm_user):
    res = await client.delete(f"/users/{pm_user.id}", headers=auth_headers(admin_user))
    assert res.status_code == 204


@pytest.mark.asyncio
async def test_delete_user_blocked_by_estimates(client, db, admin_user, pm_user):
    db.add(Estimate(creator_id=pm_user.id, project_name="P", client_name="C"))
    await db.commit()

    res = await client.delete(f"/users/{pm_user.id}", headers=auth_headers(admin_user))
    assert res.status_code == 409
    assert "estimate" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_delete_user_blocked_by_approvals(client, db, admin_user, pm_user, approver_user):
    est = Estimate(creator_id=pm_user.id, project_name="P", client_name="C")
    db.add(est)
    await db.commit()
    await db.refresh(est)
    db.add(Approval(estimate_id=est.id, approver_id=approver_user.id))
    await db.commit()

    res = await client.delete(f"/users/{approver_user.id}", headers=auth_headers(admin_user))
    assert res.status_code == 409
    assert "approval" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_delete_user_blocked_by_audit_log(client, db, admin_user, pm_user):
    est = Estimate(creator_id=pm_user.id, project_name="P", client_name="C")
    db.add(est)
    await db.commit()
    await db.refresh(est)
    db.add(AuditLog(estimate_id=est.id, actor_id=pm_user.id, to_status="submitted"))
    await db.commit()

    res = await client.delete(f"/users/{pm_user.id}", headers=auth_headers(admin_user))
    assert res.status_code == 409
    assert "audit" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_delete_user_cleans_up_login_tokens(client, db, admin_user, pm_user):
    from datetime import datetime, timedelta
    db.add(LoginToken(
        user_id=pm_user.id,
        token="t-1",
        expires_at=datetime.utcnow() + timedelta(minutes=15),
    ))
    await db.commit()

    res = await client.delete(f"/users/{pm_user.id}", headers=auth_headers(admin_user))
    assert res.status_code == 204


@pytest.mark.asyncio
async def test_delete_self_blocked(client, admin_user):
    res = await client.delete(f"/users/{admin_user.id}", headers=auth_headers(admin_user))
    assert res.status_code == 400
    assert "own" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_delete_bootstrap_admin_blocked(client, db, admin_user, monkeypatch):
    from app.config import settings
    from app.routers import users as users_router
    from app.schemas import user as user_schema

    other_admin = await _make_user(db, email="other-admin@example.com", name="Other", role="admin")
    monkeypatch.setattr(settings, "BOOTSTRAP_ADMIN_EMAIL", admin_user.email)

    res = await client.delete(f"/users/{admin_user.id}", headers=auth_headers(other_admin))
    assert res.status_code == 400
    assert "default admin" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_update_bootstrap_admin_role_blocked(client, db, admin_user, monkeypatch):
    from app.config import settings

    other_admin = await _make_user(db, email="other-admin@example.com", name="Other", role="admin")
    monkeypatch.setattr(settings, "BOOTSTRAP_ADMIN_EMAIL", admin_user.email)

    res = await client.patch(
        f"/users/{admin_user.id}",
        json={"role": "pm"},
        headers=auth_headers(other_admin),
    )
    assert res.status_code == 400
    assert "default admin" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_user_out_includes_is_bootstrap_admin_flag(client, db, admin_user, pm_user, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "BOOTSTRAP_ADMIN_EMAIL", admin_user.email)

    res = await client.get("/users", headers=auth_headers(admin_user))
    assert res.status_code == 200
    payload = {u["email"]: u for u in res.json()}
    assert payload[admin_user.email]["is_bootstrap_admin"] is True
    assert payload[pm_user.email]["is_bootstrap_admin"] is False


async def _make_user(db, *, email, name, role):
    from app.models.user import User
    user = User(email=email, name=name, role=role)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


# ── Approvers endpoint (any authenticated user) ───────────────────────────────

@pytest.mark.asyncio
async def test_list_approvers_accessible_by_pm(client, pm_user, approver_user):
    res = await client.get("/users/approvers", headers=auth_headers(pm_user))
    assert res.status_code == 200
    emails = [u["email"] for u in res.json()]
    assert approver_user.email in emails


@pytest.mark.asyncio
async def test_list_approvers_excludes_pm_and_admin(client, pm_user, approver_user, admin_user):
    res = await client.get("/users/approvers", headers=auth_headers(pm_user))
    roles = [u["role"] for u in res.json()]
    assert all(r == "approver" for r in roles)


@pytest.mark.asyncio
async def test_list_approvers_unauthenticated(client):
    res = await client.get("/users/approvers")
    assert res.status_code == 401
