import pytest
from unittest.mock import AsyncMock, patch
from tests.conftest import auth_headers

ESTIMATE_PAYLOAD = {
    "project_name": "Audit Test",
    "client_name": "Client",
    "line_items": [{"role_name": "Backend Engineer", "seniority": "mid", "hours": 5}],
    "multiplier_ids": [],
}


async def _submit_and_get_approval_id(client, pm_user, approver_user, rate_catalog):
    create_res = await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(pm_user))
    est_id = create_res.json()["id"]

    with patch("app.routers.estimates.notification_svc.send_approval_request", new_callable=AsyncMock):
        await client.post(
            f"/estimates/{est_id}/submit",
            json={"approver_id": approver_user.id},
            headers=auth_headers(pm_user),
        )

    approvals = (await client.get("/approvals", headers=auth_headers(approver_user))).json()
    return approvals[0]["id"]


@pytest.mark.asyncio
async def test_audit_log_after_submit(client, pm_user, approver_user, rate_catalog):
    ap_id = await _submit_and_get_approval_id(client, pm_user, approver_user, rate_catalog)

    res = await client.get(f"/approvals/{ap_id}/audit", headers=auth_headers(approver_user))
    assert res.status_code == 200
    logs = res.json()
    assert len(logs) == 1
    assert logs[0]["from_status"] == "draft"
    assert logs[0]["to_status"] == "submitted"


@pytest.mark.asyncio
async def test_audit_log_after_approve(client, pm_user, approver_user, rate_catalog):
    ap_id = await _submit_and_get_approval_id(client, pm_user, approver_user, rate_catalog)

    with patch("app.routers.approvals.notification_svc.send_decision_notify", new_callable=AsyncMock):
        await client.post(
            f"/approvals/{ap_id}/decide",
            json={"decision": "approved"},
            headers=auth_headers(approver_user),
        )

    res = await client.get(f"/approvals/{ap_id}/audit", headers=auth_headers(approver_user))
    logs = res.json()
    assert len(logs) == 2
    assert logs[1]["to_status"] == "approved"


@pytest.mark.asyncio
async def test_audit_log_requires_approver_role(client, pm_user, approver_user, rate_catalog):
    ap_id = await _submit_and_get_approval_id(client, pm_user, approver_user, rate_catalog)

    res = await client.get(f"/approvals/{ap_id}/audit", headers=auth_headers(pm_user))
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_audit_log_not_own_approval(client, pm_user, approver_user, rate_catalog, db):
    from app.models.user import User
    other_approver = User(email="other_approver@example.com", name="Other", role="approver")
    db.add(other_approver)
    await db.commit()
    await db.refresh(other_approver)

    ap_id = await _submit_and_get_approval_id(client, pm_user, approver_user, rate_catalog)

    res = await client.get(f"/approvals/{ap_id}/audit", headers=auth_headers(other_approver))
    assert res.status_code == 404
