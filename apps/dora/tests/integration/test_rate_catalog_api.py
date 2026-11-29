import pytest
from tests.conftest import auth_headers


@pytest.mark.asyncio
async def test_list_rate_catalog(client, pm_user, rate_catalog):
    res = await client.get("/rate-catalog", headers=auth_headers(pm_user))
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 2
    roles = [r["role_name"] for r in data]
    assert "Backend Engineer" in roles


@pytest.mark.asyncio
async def test_list_rate_catalog_unauthenticated(client):
    res = await client.get("/rate-catalog")
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_list_multipliers(client, pm_user, multiplier):
    res = await client.get("/multipliers", headers=auth_headers(pm_user))
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 1
    assert data[0]["name"] == "Rush Delivery"
    assert data[0]["factor"] == 0.20


@pytest.mark.asyncio
async def test_list_multipliers_unauthenticated(client):
    res = await client.get("/multipliers")
    assert res.status_code == 401


# ── PUT /rate-catalog/{id} ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_update_rate_admin(client, admin_user, rate_catalog):
    rate_id = rate_catalog[0].id
    res = await client.put(
        f"/rate-catalog/{rate_id}",
        json={"rate_idr": 300_000},
        headers=auth_headers(admin_user),
    )
    assert res.status_code == 200
    assert res.json()["rate_idr"] == 300_000


@pytest.mark.asyncio
async def test_update_rate_non_admin_forbidden(client, pm_user, rate_catalog):
    rate_id = rate_catalog[0].id
    res = await client.put(
        f"/rate-catalog/{rate_id}",
        json={"rate_idr": 300_000},
        headers=auth_headers(pm_user),
    )
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_update_rate_not_found(client, admin_user):
    res = await client.put(
        "/rate-catalog/99999",
        json={"rate_idr": 300_000},
        headers=auth_headers(admin_user),
    )
    assert res.status_code == 404


# ── PUT /multipliers/{id} ─────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_update_multiplier_admin(client, admin_user, multiplier):
    res = await client.put(
        f"/multipliers/{multiplier.id}",
        json={"factor": 0.30},
        headers=auth_headers(admin_user),
    )
    assert res.status_code == 200
    assert res.json()["factor"] == 0.30


@pytest.mark.asyncio
async def test_update_multiplier_non_admin_forbidden(client, pm_user, multiplier):
    res = await client.put(
        f"/multipliers/{multiplier.id}",
        json={"factor": 0.30},
        headers=auth_headers(pm_user),
    )
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_update_multiplier_not_found(client, admin_user):
    res = await client.put(
        "/multipliers/99999",
        json={"factor": 0.30},
        headers=auth_headers(admin_user),
    )
    assert res.status_code == 404
