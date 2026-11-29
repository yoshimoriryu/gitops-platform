from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.dependencies import get_db, require_role
from app.models.approval import Approval, ApprovalToken, AuditLog
from app.models.estimate import Estimate
from app.models.user import User
from app.schemas.approval import ApprovalDecide, ApprovalOut, AuditLogOut
from app.schemas.estimate import EstimateOut
from app.services import approval as approval_svc
from app.services import notification as notification_svc

router = APIRouter(prefix="/approvals", tags=["approvals"])


class ApproveResult(BaseModel):
    project_name: str
    status: str


@router.get("/approve", response_model=ApproveResult)
async def approve_via_token(token: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ApprovalToken).where(ApprovalToken.token == token))
    token_obj = result.scalar_one_or_none()
    if not token_obj or token_obj.used:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or already used link")

    result = await db.execute(select(Approval).where(Approval.id == token_obj.approval_id))
    approval = result.scalar_one_or_none()
    if not approval or approval.status != "pending":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Approval already decided")

    result = await db.execute(
        select(Estimate)
        .where(Estimate.id == approval.estimate_id)
        .options(selectinload(Estimate.line_items), selectinload(Estimate.applied_multipliers))
    )
    estimate = result.scalar_one()

    approval.status = "approved"
    approval.decided_at = datetime.utcnow()
    estimate.status = "approved"
    token_obj.used = True

    db.add(AuditLog(
        estimate_id=estimate.id,
        actor_id=approval.approver_id,
        from_status="submitted",
        to_status="approved",
    ))
    await db.commit()

    result = await db.execute(select(User).where(User.id == estimate.creator_id))
    pm = result.scalar_one()
    try:
        await notification_svc.send_decision_notify(pm.email, estimate.project_name, "approved", None, estimate.id)
    except Exception:
        pass

    return ApproveResult(project_name=estimate.project_name, status="approved")


@router.get("", response_model=list[ApprovalOut])
async def list_approvals(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("approver")),
):
    result = await db.execute(select(Approval).where(Approval.approver_id == user.id))
    return result.scalars().all()


@router.get("/{approval_id}/estimate", response_model=EstimateOut)
async def get_approval_estimate(
    approval_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("approver")),
):
    result = await db.execute(
        select(Approval).where(Approval.id == approval_id, Approval.approver_id == user.id)
    )
    approval = result.scalar_one_or_none()
    if not approval:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval not found")

    result = await db.execute(
        select(Estimate)
        .where(Estimate.id == approval.estimate_id)
        .options(selectinload(Estimate.line_items), selectinload(Estimate.applied_multipliers))
    )
    estimate = result.scalar_one_or_none()
    if not estimate:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Estimate not found")
    return estimate


@router.get("/{approval_id}", response_model=ApprovalOut)
async def get_approval(
    approval_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("approver")),
):
    result = await db.execute(
        select(Approval).where(Approval.id == approval_id, Approval.approver_id == user.id)
    )
    approval = result.scalar_one_or_none()
    if not approval:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval not found")
    return approval


@router.post("/{approval_id}/decide", response_model=ApprovalOut)
async def decide(
    approval_id: int,
    body: ApprovalDecide,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("approver")),
):
    if body.decision not in ("approved", "rejected"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Decision must be 'approved' or 'rejected'")
    if body.decision == "rejected" and not body.comment:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Comment required when rejecting")

    result = await db.execute(
        select(Approval).where(Approval.id == approval_id, Approval.approver_id == user.id)
    )
    approval = result.scalar_one_or_none()
    if not approval:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval not found")
    if approval.status != "pending":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Approval already decided")

    result = await db.execute(select(Estimate).where(Estimate.id == approval.estimate_id))
    estimate = result.scalar_one()

    result = await db.execute(select(User).where(User.id == estimate.creator_id))
    pm = result.scalar_one()

    await approval_svc.decide_approval(approval, estimate, body.decision, body.comment, user.id, db)
    await db.commit()
    await db.refresh(approval)

    try:
        await notification_svc.send_decision_notify(
            pm.email, estimate.project_name, body.decision, body.comment, estimate.id
        )
    except Exception:
        pass  # notification failure must not block the response

    return approval


@router.get("/{approval_id}/audit", response_model=list[AuditLogOut])
async def get_audit_log(
    approval_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("approver")),
):
    result = await db.execute(
        select(Approval).where(Approval.id == approval_id, Approval.approver_id == user.id)
    )
    approval = result.scalar_one_or_none()
    if not approval:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval not found")

    result = await db.execute(
        select(AuditLog)
        .where(AuditLog.estimate_id == approval.estimate_id)
        .order_by(AuditLog.created_at)
    )
    return result.scalars().all()
