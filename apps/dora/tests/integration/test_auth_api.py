import pytest
from unittest.mock import AsyncMock, patch
from datetime import datetime, timedelta, timezone

from app.models.login_token import LoginToken
from tests.conftest import auth_headers


@pytest.mark.asyncio
async def test_request_login_unknown_email_returns_200(client):
    """Never reveal whether an email is registered."""
    res = await client.post("/auth/request-login", json={"email": "nobody@example.com"})
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_request_login_known_email_sends_code(client, pm_user):
    with patch("app.routers.auth.send_login_code", new_callable=AsyncMock) as mock_send:
        res = await client.post("/auth/request-login", json={"email": pm_user.email})
    assert res.status_code == 200
    mock_send.assert_called_once()
    # third positional arg is the 6-digit code
    code_arg = mock_send.call_args[0][2]
    assert len(code_arg) == 6 and code_arg.isdigit()


@pytest.mark.asyncio
async def test_request_login_invalidates_previous_codes(client, db, pm_user):
    # Pre-seed an unused code
    db.add(LoginToken(
        user_id=pm_user.id,
        token="000000",
        expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=15),
    ))
    await db.commit()

    with patch("app.routers.auth.send_login_code", new_callable=AsyncMock):
        res = await client.post("/auth/request-login", json={"email": pm_user.email})
    assert res.status_code == 200

    # Old code is now marked used
    from sqlalchemy import select
    rows = (await db.execute(select(LoginToken).where(LoginToken.token == "000000"))).scalars().all()
    assert all(r.used for r in rows)


@pytest.mark.asyncio
async def test_request_login_publish_failure_returns_502(client, pm_user):
    with patch("app.routers.auth.send_login_code", side_effect=Exception("SQS down")):
        res = await client.post("/auth/request-login", json={"email": pm_user.email})
    assert res.status_code == 502


# ── /auth/verify-code (web flow — cookie) ────────────────────────────────────

async def _seed_code(db, user, code: str = "123456", *, expires_in_minutes: int = 15, used: bool = False):
    db.add(LoginToken(
        user_id=user.id,
        token=code,
        used=used,
        expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=expires_in_minutes),
    ))
    await db.commit()


@pytest.mark.asyncio
async def test_verify_code_web_sets_cookie(client, db, pm_user):
    await _seed_code(db, pm_user, "111222")
    res = await client.post("/auth/verify-code", json={"email": pm_user.email, "code": "111222"})
    assert res.status_code == 200
    body = res.json()
    assert "access_token" in body
    # Cookie set on the web path
    set_cookie = res.headers.get("set-cookie", "")
    assert "dora_jwt=" in set_cookie


@pytest.mark.asyncio
async def test_verify_code_mobile_returns_json_no_cookie(client, db, approver_user):
    await _seed_code(db, approver_user, "333444")
    res = await client.post(
        "/auth/verify-code",
        json={"email": approver_user.email, "code": "333444"},
        headers={"Accept": "application/json"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["access_token"]
    assert body["user"]["email"] == approver_user.email
    assert body["user"]["role"] == "approver"
    assert "set-cookie" not in {k.lower() for k in res.headers}


@pytest.mark.asyncio
async def test_verify_code_invalid(client, pm_user):
    res = await client.post("/auth/verify-code", json={"email": pm_user.email, "code": "999999"})
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_verify_code_expired(client, db, pm_user):
    await _seed_code(db, pm_user, "555666", expires_in_minutes=-1)
    res = await client.post("/auth/verify-code", json={"email": pm_user.email, "code": "555666"})
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_verify_code_used(client, db, pm_user):
    await _seed_code(db, pm_user, "777888", used=True)
    res = await client.post("/auth/verify-code", json={"email": pm_user.email, "code": "777888"})
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_verify_code_unknown_email_returns_400(client):
    res = await client.post("/auth/verify-code", json={"email": "nobody@x.com", "code": "123456"})
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_me_authenticated(client, pm_user):
    res = await client.get("/auth/me", headers=auth_headers(pm_user))
    assert res.status_code == 200
    data = res.json()
    assert data["email"] == pm_user.email
    assert data["role"] == "pm"


@pytest.mark.asyncio
async def test_me_unauthenticated(client):
    res = await client.get("/auth/me")
    assert res.status_code == 401
