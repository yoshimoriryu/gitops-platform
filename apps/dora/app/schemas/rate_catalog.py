from datetime import datetime
from pydantic import BaseModel


class RateCatalogOut(BaseModel):
    id: int
    role_name: str
    seniority: str
    rate_idr: int
    updated_at: datetime

    model_config = {"from_attributes": True}


class RateCatalogUpdate(BaseModel):
    rate_idr: int


class MultiplierOut(BaseModel):
    id: int
    name: str
    factor: float
    description: str | None = None
    updated_at: datetime

    model_config = {"from_attributes": True}


class MultiplierUpdate(BaseModel):
    name: str | None = None
    factor: float | None = None
    description: str | None = None
