import pytest
from tests.conftest import auth_headers


ESTIMATE_PAYLOAD = {
    "project_name": "Test Project",
    "client_name": "Test Client",
    "line_items": [{"role_name": "Backend Engineer", "seniority": "mid", "hours": 10}],
    "multiplier_ids": [],
}


# ── Create ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_estimate(client, pm_user, rate_catalog):
    res = await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(pm_user))
    assert res.status_code == 201
    data = res.json()
    assert data["project_name"] == "Test Project"
    assert data["status"] == "draft"
    assert data["subtotal_idr"] == 2_500_000
    assert data["total_idr"] == 2_500_000
    assert len(data["line_items"]) == 1


@pytest.mark.asyncio
async def test_create_estimate_with_multiplier(client, pm_user, rate_catalog, multiplier):
    payload = {**ESTIMATE_PAYLOAD, "multiplier_ids": [multiplier.id]}
    res = await client.post("/estimates", json=payload, headers=auth_headers(pm_user))
    assert res.status_code == 201
    data = res.json()
    assert data["total_idr"] == 3_000_000  # 2_500_000 + 20%


@pytest.mark.asyncio
async def test_create_estimate_requires_pm_role(client, approver_user):
    res = await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(approver_user))
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_create_estimate_unauthenticated(client):
    res = await client.post("/estimates", json=ESTIMATE_PAYLOAD)
    assert res.status_code == 401


# ── List ──────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_list_estimates_only_own(client, pm_user, rate_catalog, db):
    from app.models.user import User
    other_pm = User(email="other@example.com", name="Other", role="pm")
    db.add(other_pm)
    await db.commit()
    await db.refresh(other_pm)

    await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(pm_user))
    await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(other_pm))

    res = await client.get("/estimates", headers=auth_headers(pm_user))
    assert res.status_code == 200
    assert len(res.json()) == 1


# ── Get ───────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_estimate(client, pm_user, rate_catalog):
    create_res = await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(pm_user))
    est_id = create_res.json()["id"]

    res = await client.get(f"/estimates/{est_id}", headers=auth_headers(pm_user))
    assert res.status_code == 200
    assert res.json()["id"] == est_id


@pytest.mark.asyncio
async def test_get_estimate_not_own(client, pm_user, rate_catalog, db):
    from app.models.user import User
    other_pm = User(email="other@example.com", name="Other", role="pm")
    db.add(other_pm)
    await db.commit()
    await db.refresh(other_pm)

    create_res = await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(other_pm))
    est_id = create_res.json()["id"]

    res = await client.get(f"/estimates/{est_id}", headers=auth_headers(pm_user))
    assert res.status_code == 404


# ── Delete ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_delete_draft_estimate(client, pm_user, rate_catalog):
    create_res = await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(pm_user))
    est_id = create_res.json()["id"]

    res = await client.delete(f"/estimates/{est_id}", headers=auth_headers(pm_user))
    assert res.status_code == 204

    get_res = await client.get(f"/estimates/{est_id}", headers=auth_headers(pm_user))
    assert get_res.status_code == 404


# ── Submit ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_submit_estimate(client, pm_user, approver_user, rate_catalog):
    from unittest.mock import AsyncMock, patch
    create_res = await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(pm_user))
    est_id = create_res.json()["id"]

    with patch("app.routers.estimates.notification_svc.send_approval_request", new_callable=AsyncMock):
        res = await client.post(
            f"/estimates/{est_id}/submit",
            json={"approver_id": approver_user.id},
            headers=auth_headers(pm_user),
        )
    assert res.status_code == 200
    assert res.json()["status"] == "submitted"


@pytest.mark.asyncio
async def test_submit_invalid_approver(client, pm_user, rate_catalog):
    create_res = await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(pm_user))
    est_id = create_res.json()["id"]

    res = await client.post(
        f"/estimates/{est_id}/submit",
        json={"approver_id": 99999},
        headers=auth_headers(pm_user),
    )
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_delete_submitted_estimate_blocked(client, pm_user, approver_user, rate_catalog):
    from unittest.mock import AsyncMock, patch
    create_res = await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(pm_user))
    est_id = create_res.json()["id"]

    with patch("app.routers.estimates.notification_svc.send_approval_request", new_callable=AsyncMock):
        await client.post(
            f"/estimates/{est_id}/submit",
            json={"approver_id": approver_user.id},
            headers=auth_headers(pm_user),
        )

    res = await client.delete(f"/estimates/{est_id}", headers=auth_headers(pm_user))
    assert res.status_code == 400
