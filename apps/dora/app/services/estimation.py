from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.estimate import Estimate, EstimateLineItem, EstimateMultiplier
from app.models.rate_catalog import Multiplier, RateCatalog


async def recalculate(
    estimate: Estimate,
    line_items: list[EstimateLineItem],
    multipliers: list[EstimateMultiplier],
) -> None:
    subtotal = sum(item.subtotal_idr for item in line_items)
    estimate.subtotal_idr = subtotal

    total = subtotal
    for em in multipliers:
        total += int(subtotal * em.factor_snapshot)
    estimate.total_idr = total


async def build_line_items(
    line_items_data: list[dict],
    estimate_id: int,
    db: AsyncSession,
) -> list[EstimateLineItem]:
    items = []
    for li in line_items_data:
        result = await db.execute(
            select(RateCatalog).where(
                RateCatalog.role_name == li["role_name"],
                RateCatalog.seniority == li["seniority"],
            )
        )
        rate_entry = result.scalar_one_or_none()
        rate = rate_entry.rate_idr if rate_entry else 0
        items.append(EstimateLineItem(
            estimate_id=estimate_id,
            role_name=li["role_name"],
            seniority=li["seniority"],
            hours=li["hours"],
            rate_snapshot=rate,
            subtotal_idr=li["hours"] * rate,
        ))
    return items


async def build_multipliers(
    multiplier_ids: list[int],
    estimate_id: int,
    db: AsyncSession,
) -> list[EstimateMultiplier]:
    items = []
    for mid in multiplier_ids:
        result = await db.execute(select(Multiplier).where(Multiplier.id == mid))
        m = result.scalar_one_or_none()
        if m:
            items.append(EstimateMultiplier(
                estimate_id=estimate_id,
                multiplier_id=mid,
                factor_snapshot=m.factor,
            ))
    return items
