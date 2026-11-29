from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.dependencies import get_db, require_role
from app.models.approval import Approval
from app.models.estimate import Estimate
from app.models.user import User
from app.schemas.estimate import EstimateCreate, EstimateOut, EstimateSubmit, EstimateUpdate
from app.services import approval as approval_svc
from app.services import notification as notification_svc
from app.services import estimation as estimation_svc

router = APIRouter(prefix="/estimates", tags=["estimates"])

_LOAD_FULL = [selectinload(Estimate.line_items), selectinload(Estimate.applied_multipliers)]


async def _fetch_draft_for_pm(estimate_id: int, pm: User, db: AsyncSession) -> Estimate:
    result = await db.execute(
        select(Estimate)
        .where(Estimate.id == estimate_id, Estimate.creator_id == pm.id)
        .options(*_LOAD_FULL)
    )
    e = result.scalar_one_or_none()
    if not e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Estimate not found")
    return e


@router.get("", response_model=list[EstimateOut])
async def list_estimates(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("pm")),
):
    estimates = (await db.execute(
        select(Estimate).where(Estimate.creator_id == user.id).options(*_LOAD_FULL)
    )).scalars().all()

    # fetch approver names + decision details in one query
    estimate_ids = [e.id for e in estimates]
    approval_map: dict[int, tuple] = {}
    if estimate_ids:
        rows = (await db.execute(
            select(
                Approval.estimate_id,
                User.name,
                User.email,
                Approval.status,
                Approval.comment,
                Approval.decided_at,
            )
            .join(User, User.id == Approval.approver_id)
            .where(Approval.estimate_id.in_(estimate_ids))
        )).all()
        approval_map = {
            row.estimate_id: (row.name or row.email, row.status, row.comment, row.decided_at)
            for row in rows
        }

    out = []
    for e in estimates:
        d = EstimateOut.model_validate(e)
        if (info := approval_map.get(e.id)):
            d.approver_name, d.approval_status, d.approval_comment, d.approval_decided_at = info
        out.append(d)
    return out


@router.post("", response_model=EstimateOut, status_code=status.HTTP_201_CREATED)
async def create_estimate(
    body: EstimateCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("pm")),
):
    estimate = Estimate(
        creator_id=user.id,
        project_name=body.project_name,
        client_name=body.client_name,
    )
    db.add(estimate)
    await db.flush()

    line_items = await estimation_svc.build_line_items(
        [li.model_dump() for li in body.line_items], estimate.id, db
    )
    multipliers = await estimation_svc.build_multipliers(body.multiplier_ids, estimate.id, db)
    for item in line_items:
        db.add(item)
    for m in multipliers:
        db.add(m)

    await estimation_svc.recalculate(estimate, line_items, multipliers)
    await db.commit()

    result = await db.execute(
        select(Estimate).where(Estimate.id == estimate.id).options(*_LOAD_FULL)
    )
    return result.scalar_one()


@router.get("/{estimate_id}", response_model=EstimateOut)
async def get_estimate(
    estimate_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("pm")),
):
    estimate = await _fetch_draft_for_pm(estimate_id, user, db)
    out = EstimateOut.model_validate(estimate)

    row = (await db.execute(
        select(User.name, User.email, Approval.status, Approval.comment, Approval.decided_at)
        .join(User, User.id == Approval.approver_id)
        .where(Approval.estimate_id == estimate_id)
    )).one_or_none()
    if row:
        out.approver_name = row.name or row.email
        out.approval_status = row.status
        out.approval_comment = row.comment
        out.approval_decided_at = row.decided_at
    return out


@router.patch("/{estimate_id}", response_model=EstimateOut)
async def update_estimate(
    estimate_id: int,
    body: EstimateUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("pm")),
):
    estimate = await _fetch_draft_for_pm(estimate_id, user, db)
    if estimate.status != "draft":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only draft estimates can be edited")

    if body.project_name is not None:
        estimate.project_name = body.project_name
    if body.client_name is not None:
        estimate.client_name = body.client_name

    current_items = list(estimate.line_items)
    current_mults = list(estimate.applied_multipliers)

    if body.line_items is not None:
        for item in current_items:
            await db.delete(item)
        current_items = await estimation_svc.build_line_items(
            [li.model_dump() for li in body.line_items], estimate.id, db
        )
        for item in current_items:
            db.add(item)

    if body.multiplier_ids is not None:
        for m in current_mults:
            await db.delete(m)
        current_mults = await estimation_svc.build_multipliers(body.multiplier_ids, estimate.id, db)
        for m in current_mults:
            db.add(m)

    await estimation_svc.recalculate(estimate, current_items, current_mults)
    await db.commit()

    result = await db.execute(
        select(Estimate).where(Estimate.id == estimate.id).options(*_LOAD_FULL)
    )
    return result.scalar_one()


@router.delete("/{estimate_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_estimate(
    estimate_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("pm")),
):
    estimate = await _fetch_draft_for_pm(estimate_id, user, db)
    if estimate.status != "draft":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only draft estimates can be deleted")
    await db.delete(estimate)
    await db.commit()


@router.post("/{estimate_id}/submit", response_model=EstimateOut)
async def submit_estimate(
    estimate_id: int,
    body: EstimateSubmit,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("pm")),
):
    estimate = await _fetch_draft_for_pm(estimate_id, user, db)
    if estimate.status != "draft":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only draft estimates can be submitted")

    result = await db.execute(
        select(User).where(User.id == body.approver_id, User.role == "approver")
    )
    approver = result.scalar_one_or_none()
    if not approver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approver not found")

    await approval_svc.submit_estimate(estimate, body.approver_id, user.id, db)
    await db.commit()

    try:
        await notification_svc.send_approval_request(
            approver.email, user.name or user.email, estimate.project_name
        )
    except Exception:
        pass  # notification failure must not block the response

    result = await db.execute(
        select(Estimate).where(Estimate.id == estimate.id).options(*_LOAD_FULL)
    )
    return result.scalar_one()
