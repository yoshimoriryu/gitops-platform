import pytest
from sqlalchemy import select
from unittest.mock import AsyncMock, patch

from app.models.approval import Approval, ApprovalToken
from tests.conftest import auth_headers

ESTIMATE_PAYLOAD = {
    "project_name": "Approve Test",
    "client_name": "Client",
    "line_items": [{"role_name": "Backend Engineer", "seniority": "mid", "hours": 10}],
    "multiplier_ids": [],
}


async def _submit_estimate(client, pm_user, approver_user, rate_catalog) -> int:
    create_res = await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(pm_user))
    est_id = create_res.json()["id"]

    with patch("app.routers.estimates.notification_svc.send_approval_request", new_callable=AsyncMock):
        await client.post(
            f"/estimates/{est_id}/submit",
            json={"approver_id": approver_user.id},
            headers=auth_headers(pm_user),
        )

    return est_id


async def _fetch_approval_token(db, estimate_id: int) -> str:
    appr = (await db.execute(select(Approval).where(Approval.estimate_id == estimate_id))).scalar_one()
    tok = (await db.execute(select(ApprovalToken).where(ApprovalToken.approval_id == appr.id))).scalar_one()
    return tok.token


# ── One-click approve via token ───────────────────────────────────────────────

@pytest.mark.asyncio
async def test_approve_via_token(client, db, pm_user, approver_user, rate_catalog):
    est_id = await _submit_estimate(client, pm_user, approver_user, rate_catalog)
    token = await _fetch_approval_token(db, est_id)

    with patch("app.routers.approvals.notification_svc.send_decision_notify", new_callable=AsyncMock):
        res = await client.get(f"/approvals/approve?token={token}")

    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "approved"
    assert data["project_name"] == "Approve Test"

    # Estimate status should now be approved
    est_res = await client.get(f"/estimates/{est_id}", headers=auth_headers(pm_user))
    assert est_res.json()["status"] == "approved"


@pytest.mark.asyncio
async def test_approve_token_single_use(client, db, pm_user, approver_user, rate_catalog):
    est_id = await _submit_estimate(client, pm_user, approver_user, rate_catalog)
    token = await _fetch_approval_token(db, est_id)

    with patch("app.routers.approvals.notification_svc.send_decision_notify", new_callable=AsyncMock):
        first = await client.get(f"/approvals/approve?token={token}")
        second = await client.get(f"/approvals/approve?token={token}")

    assert first.status_code == 200
    assert second.status_code == 400


@pytest.mark.asyncio
async def test_approve_invalid_token(client):
    res = await client.get("/approvals/approve?token=fake-token-xyz")
    assert res.status_code == 400


# ── Get single approval ───────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_approval(client, pm_user, approver_user, rate_catalog):
    await _submit_estimate(client, pm_user, approver_user, rate_catalog)
    approvals = (await client.get("/approvals", headers=auth_headers(approver_user))).json()
    ap_id = approvals[0]["id"]

    res = await client.get(f"/approvals/{ap_id}", headers=auth_headers(approver_user))
    assert res.status_code == 200
    assert res.json()["id"] == ap_id
    assert res.json()["status"] == "pending"


@pytest.mark.asyncio
async def test_get_approval_not_own(client, pm_user, approver_user, rate_catalog, db):
    from app.models.user import User
    other = User(email="other_approver@example.com", name="Other", role="approver")
    db.add(other)
    await db.commit()
    await db.refresh(other)

    await _submit_estimate(client, pm_user, approver_user, rate_catalog)
    approvals = (await client.get("/approvals", headers=auth_headers(approver_user))).json()
    ap_id = approvals[0]["id"]

    res = await client.get(f"/approvals/{ap_id}", headers=auth_headers(other))
    assert res.status_code == 404


# ── Approver views estimate detail ────────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_approval_estimate(client, pm_user, approver_user, rate_catalog):
    await _submit_estimate(client, pm_user, approver_user, rate_catalog)
    approvals = (await client.get("/approvals", headers=auth_headers(approver_user))).json()
    ap_id = approvals[0]["id"]

    res = await client.get(f"/approvals/{ap_id}/estimate", headers=auth_headers(approver_user))
    assert res.status_code == 200
    data = res.json()
    assert data["project_name"] == "Approve Test"
    assert "line_items" in data


@pytest.mark.asyncio
async def test_get_approval_estimate_not_own(client, pm_user, approver_user, rate_catalog, db):
    from app.models.user import User
    other = User(email="other_approver2@example.com", name="Other", role="approver")
    db.add(other)
    await db.commit()
    await db.refresh(other)

    await _submit_estimate(client, pm_user, approver_user, rate_catalog)
    approvals = (await client.get("/approvals", headers=auth_headers(approver_user))).json()
    ap_id = approvals[0]["id"]

    res = await client.get(f"/approvals/{ap_id}/estimate", headers=auth_headers(other))
    assert res.status_code == 404


# ── Approver inbox ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_list_approvals(client, pm_user, approver_user, rate_catalog):
    await _submit_estimate(client, pm_user, approver_user, rate_catalog)

    res = await client.get("/approvals", headers=auth_headers(approver_user))
    assert res.status_code == 200
    assert len(res.json()) == 1


@pytest.mark.asyncio
async def test_list_approvals_requires_approver_role(client, pm_user):
    res = await client.get("/approvals", headers=auth_headers(pm_user))
    assert res.status_code == 403


# ── Decide via web (approver logged in) ───────────────────────────────────────

@pytest.mark.asyncio
async def test_decide_approve(client, pm_user, approver_user, rate_catalog):
    await _submit_estimate(client, pm_user, approver_user, rate_catalog)
    approvals = (await client.get("/approvals", headers=auth_headers(approver_user))).json()
    ap_id = approvals[0]["id"]

    with patch("app.routers.approvals.notification_svc.send_decision_notify", new_callable=AsyncMock):
        res = await client.post(
            f"/approvals/{ap_id}/decide",
            json={"decision": "approved"},
            headers=auth_headers(approver_user),
        )
    assert res.status_code == 200
    assert res.json()["status"] == "approved"


@pytest.mark.asyncio
async def test_decide_reject_requires_comment(client, pm_user, approver_user, rate_catalog):
    await _submit_estimate(client, pm_user, approver_user, rate_catalog)
    approvals = (await client.get("/approvals", headers=auth_headers(approver_user))).json()
    ap_id = approvals[0]["id"]

    res = await client.post(
        f"/approvals/{ap_id}/decide",
        json={"decision": "rejected"},
        headers=auth_headers(approver_user),
    )
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_decide_reject_with_comment(client, pm_user, approver_user, rate_catalog):
    await _submit_estimate(client, pm_user, approver_user, rate_catalog)
    approvals = (await client.get("/approvals", headers=auth_headers(approver_user))).json()
    ap_id = approvals[0]["id"]

    with patch("app.routers.approvals.notification_svc.send_decision_notify", new_callable=AsyncMock):
        res = await client.post(
            f"/approvals/{ap_id}/decide",
            json={"decision": "rejected", "comment": "Budget too high"},
            headers=auth_headers(approver_user),
        )
    assert res.status_code == 200
    assert res.json()["status"] == "rejected"
    assert res.json()["comment"] == "Budget too high"
