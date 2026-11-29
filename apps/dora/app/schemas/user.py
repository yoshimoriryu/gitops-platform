from datetime import datetime
from pydantic import BaseModel, computed_field

from app.config import settings


class UserBase(BaseModel):
    email: str
    name: str | None = None
    role: str


class UserCreate(UserBase):
    pass


class UserUpdate(BaseModel):
    name: str | None = None
    role: str | None = None


class UserOut(UserBase):
    id: int
    created_at: datetime

    @computed_field
    @property
    def is_bootstrap_admin(self) -> bool:
        return bool(
            settings.BOOTSTRAP_ADMIN_EMAIL
            and self.email == settings.BOOTSTRAP_ADMIN_EMAIL
        )

    model_config = {"from_attributes": True}
