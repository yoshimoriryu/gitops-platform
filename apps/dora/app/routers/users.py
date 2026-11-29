from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.dependencies import get_current_user, get_db, require_role
from app.models.approval import Approval, AuditLog
from app.models.estimate import Estimate
from app.models.login_token import LoginToken
from app.models.user import User
from app.schemas.user import UserCreate, UserOut, UserUpdate


def _is_bootstrap_admin(user: User) -> bool:
    return bool(
        settings.BOOTSTRAP_ADMIN_EMAIL
        and user.email == settings.BOOTSTRAP_ADMIN_EMAIL
    )

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/approvers", response_model=list[UserOut])
async def list_approvers(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    result = await db.execute(select(User).where(User.role == "approver"))
    return result.scalars().all()


@router.get("", response_model=list[UserOut])
async def list_users(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    result = await db.execute(select(User))
    return result.scalars().all()


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(
    body: UserCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    user = User(**body.model_dump())
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: int,
    body: UserUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    update_fields = body.model_dump(exclude_none=True)
    if _is_bootstrap_admin(user) and "role" in update_fields and update_fields["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The default admin (configured via BOOTSTRAP_ADMIN_EMAIL) cannot have its role changed.",
        )

    for field, value in update_fields.items():
        setattr(user, field, value)
    await db.commit()
    await db.refresh(user)
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own account.",
        )

    if _is_bootstrap_admin(user):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The default admin (configured via BOOTSTRAP_ADMIN_EMAIL) cannot be deleted.",
        )

    # Block deletion when the user is referenced by business records.
    # Cascading those would wipe financial/audit history, so the admin must
    # reassign or remove those records explicitly first.
    refs: list[str] = []
    estimate_count = await db.scalar(
        select(func.count()).select_from(Estimate).where(Estimate.creator_id == user_id)
    )
    if estimate_count:
        refs.append(f"{estimate_count} estimate(s)")
    approval_count = await db.scalar(
        select(func.count()).select_from(Approval).where(Approval.approver_id == user_id)
    )
    if approval_count:
        refs.append(f"{approval_count} approval(s)")
    audit_count = await db.scalar(
        select(func.count()).select_from(AuditLog).where(AuditLog.actor_id == user_id)
    )
    if audit_count:
        refs.append(f"{audit_count} audit log entry/entries")

    if refs:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot delete {user.email}: still referenced by "
                + ", ".join(refs)
                + ". Reassign or remove those records first."
            ),
        )

    # Login tokens are ephemeral — safe to clean up in the same transaction.
    await db.execute(delete(LoginToken).where(LoginToken.user_id == user_id))

    await db.delete(user)
    await db.commit()
