from datetime import datetime
from pydantic import BaseModel


class ApprovalDecide(BaseModel):
    decision: str  # approved | rejected
    comment: str | None = None


class ApprovalOut(BaseModel):
    id: int
    estimate_id: int
    approver_id: int
    status: str
    comment: str | None = None
    decided_at: datetime | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditLogOut(BaseModel):
    id: int
    estimate_id: int
    actor_id: int
    from_status: str | None = None
    to_status: str
    comment: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
