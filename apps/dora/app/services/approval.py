from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.approval import Approval, ApprovalToken, AuditLog
from app.models.estimate import Estimate


async def submit_estimate(
    estimate: Estimate,
    approver_id: int,
    actor_id: int,
    db: AsyncSession,
) -> tuple[Approval, str]:
    from_status = estimate.status
    estimate.status = "submitted"

    approval = Approval(estimate_id=estimate.id, approver_id=approver_id, status="pending")
    db.add(approval)
    await db.flush()  # get approval.id

    token_obj = ApprovalToken(approval_id=approval.id)
    db.add(token_obj)
    await db.flush()  # get token value

    db.add(AuditLog(
        estimate_id=estimate.id,
        actor_id=actor_id,
        from_status=from_status,
        to_status="submitted",
    ))
    return approval, token_obj.token


async def decide_approval(
    approval: Approval,
    estimate: Estimate,
    decision: str,
    comment: str | None,
    actor_id: int,
    db: AsyncSession,
) -> None:
    from_status = estimate.status
    approval.status = decision
    approval.comment = comment
    approval.decided_at = datetime.utcnow()
    estimate.status = decision

    db.add(AuditLog(
        estimate_id=estimate.id,
        actor_id=actor_id,
        from_status=from_status,
        to_status=decision,
        comment=comment,
    ))
