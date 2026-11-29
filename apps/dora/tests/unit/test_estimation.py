import pytest
from app.models.estimate import Estimate, EstimateLineItem, EstimateMultiplier
from app.services.estimation import recalculate, build_line_items, build_multipliers


# ── recalculate ───────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_recalculate_no_multipliers():
    estimate = Estimate(project_name="P", client_name="C", creator_id=1)
    items = [
        EstimateLineItem(estimate_id=1, role_name="BE", seniority="mid", hours=10, rate_snapshot=250_000, subtotal_idr=2_500_000),
        EstimateLineItem(estimate_id=1, role_name="FE", seniority="junior", hours=5, rate_snapshot=140_000, subtotal_idr=700_000),
    ]
    await recalculate(estimate, items, [])
    assert estimate.subtotal_idr == 3_200_000
    assert estimate.total_idr == 3_200_000


@pytest.mark.asyncio
async def test_recalculate_with_multiplier():
    estimate = Estimate(project_name="P", client_name="C", creator_id=1)
    items = [
        EstimateLineItem(estimate_id=1, role_name="BE", seniority="mid", hours=10, rate_snapshot=250_000, subtotal_idr=2_500_000),
    ]
    multipliers = [
        EstimateMultiplier(estimate_id=1, multiplier_id=1, factor_snapshot=0.20),
    ]
    await recalculate(estimate, items, multipliers)
    assert estimate.subtotal_idr == 2_500_000
    assert estimate.total_idr == 3_000_000  # 2_500_000 + 20%


@pytest.mark.asyncio
async def test_recalculate_with_discount():
    estimate = Estimate(project_name="P", client_name="C", creator_id=1)
    items = [
        EstimateLineItem(estimate_id=1, role_name="BE", seniority="mid", hours=10, rate_snapshot=250_000, subtotal_idr=2_500_000),
    ]
    multipliers = [
        EstimateMultiplier(estimate_id=1, multiplier_id=2, factor_snapshot=-0.10),
    ]
    await recalculate(estimate, items, multipliers)
    assert estimate.total_idr == 2_250_000  # 2_500_000 - 10%


@pytest.mark.asyncio
async def test_recalculate_empty():
    estimate = Estimate(project_name="P", client_name="C", creator_id=1)
    await recalculate(estimate, [], [])
    assert estimate.subtotal_idr == 0
    assert estimate.total_idr == 0


# ── build_line_items ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_build_line_items_known_rate(db, rate_catalog):
    items = await build_line_items(
        [{"role_name": "Backend Engineer", "seniority": "mid", "hours": 8}],
        estimate_id=1,
        db=db,
    )
    assert len(items) == 1
    assert items[0].rate_snapshot == 250_000
    assert items[0].subtotal_idr == 2_000_000
    assert items[0].hours == 8


@pytest.mark.asyncio
async def test_build_line_items_unknown_rate(db):
    items = await build_line_items(
        [{"role_name": "Unknown Role", "seniority": "mid", "hours": 5}],
        estimate_id=1,
        db=db,
    )
    assert items[0].rate_snapshot == 0
    assert items[0].subtotal_idr == 0


@pytest.mark.asyncio
async def test_build_multipliers_known(db, multiplier):
    mults = await build_multipliers([multiplier.id], estimate_id=1, db=db)
    assert len(mults) == 1
    assert mults[0].factor_snapshot == 0.20


@pytest.mark.asyncio
async def test_build_multipliers_unknown_id(db):
    mults = await build_multipliers([99999], estimate_id=1, db=db)
    assert mults == []
