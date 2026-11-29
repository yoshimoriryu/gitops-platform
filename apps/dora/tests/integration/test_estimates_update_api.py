import pytest
from unittest.mock import AsyncMock, patch
from tests.conftest import auth_headers

ESTIMATE_PAYLOAD = {
    "project_name": "Original",
    "client_name": "Client A",
    "line_items": [{"role_name": "Backend Engineer", "seniority": "mid", "hours": 10}],
    "multiplier_ids": [],
}


@pytest.mark.asyncio
async def test_update_project_name(client, pm_user, rate_catalog):
    create_res = await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(pm_user))
    est_id = create_res.json()["id"]

    res = await client.patch(
        f"/estimates/{est_id}",
        json={"project_name": "Updated Name"},
        headers=auth_headers(pm_user),
    )
    assert res.status_code == 200
    assert res.json()["project_name"] == "Updated Name"
    assert res.json()["client_name"] == "Client A"  # unchanged


@pytest.mark.asyncio
async def test_update_line_items_recalculates_total(client, pm_user, rate_catalog):
    create_res = await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(pm_user))
    est_id = create_res.json()["id"]
    original_total = create_res.json()["total_idr"]

    res = await client.patch(
        f"/estimates/{est_id}",
        json={"line_items": [{"role_name": "Backend Engineer", "seniority": "mid", "hours": 20}]},
        headers=auth_headers(pm_user),
    )
    assert res.status_code == 200
    assert res.json()["total_idr"] == original_total * 2


@pytest.mark.asyncio
async def test_update_adds_multiplier(client, pm_user, rate_catalog, multiplier):
    create_res = await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(pm_user))
    est_id = create_res.json()["id"]
    base_total = create_res.json()["total_idr"]

    res = await client.patch(
        f"/estimates/{est_id}",
        json={"multiplier_ids": [multiplier.id]},
        headers=auth_headers(pm_user),
    )
    assert res.status_code == 200
    assert res.json()["total_idr"] == int(base_total * 1.20)


@pytest.mark.asyncio
async def test_update_submitted_estimate_blocked(client, pm_user, approver_user, rate_catalog):
    create_res = await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(pm_user))
    est_id = create_res.json()["id"]

    with patch("app.routers.estimates.notification_svc.send_approval_request", new_callable=AsyncMock):
        await client.post(
            f"/estimates/{est_id}/submit",
            json={"approver_id": approver_user.id},
            headers=auth_headers(pm_user),
        )

    res = await client.patch(
        f"/estimates/{est_id}",
        json={"project_name": "Should Fail"},
        headers=auth_headers(pm_user),
    )
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_update_not_own_estimate(client, pm_user, rate_catalog, db):
    from app.models.user import User
    other = User(email="other@example.com", name="Other", role="pm")
    db.add(other)
    await db.commit()
    await db.refresh(other)

    create_res = await client.post("/estimates", json=ESTIMATE_PAYLOAD, headers=auth_headers(other))
    est_id = create_res.json()["id"]

    res = await client.patch(
        f"/estimates/{est_id}",
        json={"project_name": "Hijack"},
        headers=auth_headers(pm_user),
    )
    assert res.status_code == 404
