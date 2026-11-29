from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_current_user, get_db, require_role
from app.models.rate_catalog import Multiplier, RateCatalog
from app.models.user import User
from app.schemas.rate_catalog import (
    MultiplierOut,
    MultiplierUpdate,
    RateCatalogOut,
    RateCatalogUpdate,
)

router = APIRouter(tags=["rate-catalog"])


@router.get("/rate-catalog", response_model=list[RateCatalogOut])
async def list_rate_catalog(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    result = await db.execute(select(RateCatalog))
    return result.scalars().all()


@router.put("/rate-catalog/{rate_id}", response_model=RateCatalogOut)
async def update_rate(
    rate_id: int,
    body: RateCatalogUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    result = await db.execute(select(RateCatalog).where(RateCatalog.id == rate_id))
    entry = result.scalar_one_or_none()
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rate entry not found")
    entry.rate_idr = body.rate_idr
    await db.commit()
    await db.refresh(entry)
    return entry


@router.get("/multipliers", response_model=list[MultiplierOut])
async def list_multipliers(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    result = await db.execute(select(Multiplier))
    return result.scalars().all()


@router.put("/multipliers/{multiplier_id}", response_model=MultiplierOut)
async def update_multiplier(
    multiplier_id: int,
    body: MultiplierUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    result = await db.execute(select(Multiplier).where(Multiplier.id == multiplier_id))
    m = result.scalar_one_or_none()
    if not m:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Multiplier not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(m, field, value)
    await db.commit()
    await db.refresh(m)
    return m
