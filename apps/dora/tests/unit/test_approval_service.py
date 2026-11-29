import pytest
from datetime import datetime, timezone
from app.models.approval import Approval, AuditLog
from app.models.estimate import Estimate
from app.services.approval import submit_estimate, decide_approval


@pytest.mark.asyncio
async def test_submit_estimate_creates_approval(db, pm_user, approver_user):
    estimate = Estimate(creator_id=pm_user.id, project_name="P", client_name="C", status="draft")
    db.add(estimate)
    await db.flush()

    approval, token = await submit_estimate(estimate, approver_user.id, pm_user.id, db)
    await db.commit()

    assert estimate.status == "submitted"
    assert approval.approver_id == approver_user.id
    assert approval.status == "pending"
    assert token is not None and len(token) > 0


@pytest.mark.asyncio
async def test_submit_estimate_creates_audit_log(db, pm_user, approver_user):
    from sqlalchemy import select
    estimate = Estimate(creator_id=pm_user.id, project_name="P", client_name="C", status="draft")
    db.add(estimate)
    await db.flush()

    await submit_estimate(estimate, approver_user.id, pm_user.id, db)
    await db.commit()

    logs = (await db.execute(select(AuditLog).where(AuditLog.estimate_id == estimate.id))).scalars().all()
    assert len(logs) == 1
    assert logs[0].from_status == "draft"
    assert logs[0].to_status == "submitted"


@pytest.mark.asyncio
async def test_decide_approval_approved(db, pm_user, approver_user):
    estimate = Estimate(creator_id=pm_user.id, project_name="P", client_name="C", status="submitted")
    db.add(estimate)
    await db.flush()

    approval = Approval(estimate_id=estimate.id, approver_id=approver_user.id, status="pending")
    db.add(approval)
    await db.flush()

    await decide_approval(approval, estimate, "approved", None, approver_user.id, db)
    await db.commit()

    assert approval.status == "approved"
    assert estimate.status == "approved"
    assert approval.decided_at is not None


@pytest.mark.asyncio
async def test_decide_approval_rejected_with_comment(db, pm_user, approver_user):
    estimate = Estimate(creator_id=pm_user.id, project_name="P", client_name="C", status="submitted")
    db.add(estimate)
    await db.flush()

    approval = Approval(estimate_id=estimate.id, approver_id=approver_user.id, status="pending")
    db.add(approval)
    await db.flush()

    await decide_approval(approval, estimate, "rejected", "Too expensive", approver_user.id, db)
    await db.commit()

    assert approval.status == "rejected"
    assert estimate.status == "rejected"
    assert approval.comment == "Too expensive"


@pytest.mark.asyncio
async def test_decide_approval_creates_audit_log(db, pm_user, approver_user):
    from sqlalchemy import select
    estimate = Estimate(creator_id=pm_user.id, project_name="P", client_name="C", status="submitted")
    db.add(estimate)
    await db.flush()

    approval = Approval(estimate_id=estimate.id, approver_id=approver_user.id, status="pending")
    db.add(approval)
    await db.flush()

    await decide_approval(approval, estimate, "approved", None, approver_user.id, db)
    await db.commit()

    logs = (await db.execute(select(AuditLog).where(AuditLog.estimate_id == estimate.id))).scalars().all()
    assert len(logs) == 1
    assert logs[0].to_status == "approved"
    assert logs[0].actor_id == approver_user.id
