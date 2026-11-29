from datetime import datetime
from pydantic import BaseModel


class LineItemIn(BaseModel):
    role_name: str
    seniority: str
    hours: int


class LineItemOut(BaseModel):
    id: int
    role_name: str
    seniority: str
    hours: int
    rate_snapshot: int
    subtotal_idr: int

    model_config = {"from_attributes": True}


class AppliedMultiplierOut(BaseModel):
    id: int
    multiplier_id: int
    factor_snapshot: float

    model_config = {"from_attributes": True}


class EstimateCreate(BaseModel):
    project_name: str
    client_name: str
    line_items: list[LineItemIn] = []
    multiplier_ids: list[int] = []


class EstimateUpdate(BaseModel):
    project_name: str | None = None
    client_name: str | None = None
    line_items: list[LineItemIn] | None = None
    multiplier_ids: list[int] | None = None


class EstimateSubmit(BaseModel):
    approver_id: int


class EstimateOut(BaseModel):
    id: int
    creator_id: int
    project_name: str
    client_name: str
    status: str
    subtotal_idr: int
    total_idr: int
    created_at: datetime
    updated_at: datetime
    line_items: list[LineItemOut] = []
    applied_multipliers: list[AppliedMultiplierOut] = []
    approver_name: str | None = None
    # Snapshot of the approver's decision so the PM can see WHY their estimate
    # was rejected (and when). Populated only once the approval is decided.
    approval_status: str | None = None
    approval_comment: str | None = None
    approval_decided_at: datetime | None = None

    model_config = {"from_attributes": True}
