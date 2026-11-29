import logging
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import COOKIE_NAME, get_current_user, get_db
from app.models.login_token import LoginToken
from app.models.user import User
from app.schemas.user import UserOut
from app.services.auth import create_access_token
from app.services.notification import send_login_code
from app.config import settings

logger = logging.getLogger("app.auth")

router = APIRouter(prefix="/auth", tags=["auth"])

TOKEN_TTL_MINUTES = 15


class LoginRequest(BaseModel):
    email: str


class VerifyCodeRequest(BaseModel):
    email: str
    code: str


@router.post("/request-login", status_code=status.HTTP_200_OK)
async def request_login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()

    # Always return 200 to avoid leaking which emails are registered
    if not user:
        return {"detail": "If that email is registered, a login code has been sent."}

    # Invalidate any prior unused codes for this user — only the freshest
    # request-login can succeed.
    await db.execute(
        update(LoginToken).where(
            LoginToken.user_id == user.id,
            LoginToken.used.is_(False),
        ).values(used=True)
    )

    # 6-digit zero-padded code. 1M-space brute force is the reason we keep
    # single-use + short TTL.
    code = f"{secrets.randbelow(1_000_000):06d}"
    expires_at = (datetime.now(timezone.utc) + timedelta(minutes=TOKEN_TTL_MINUTES)).replace(tzinfo=None)
    db.add(LoginToken(user_id=user.id, token=code, expires_at=expires_at))
    await db.commit()

    try:
        await send_login_code(user.email, user.name or user.email, code)
    except Exception as e:
        logger.error("Failed to send login email to %s: %s", user.email, e, exc_info=True)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Failed to send login email: {e}")

    return {"detail": "If that email is registered, a login code has been sent."}


class VerifyCodeResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


@router.post("/verify-code")
async def verify_code(
    body: VerifyCodeRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    accept: str | None = Header(default=None),
):
    """Exchange an email + 6-digit code for a JWT.

    Web clients (maps) get the JWT in an HttpOnly cookie. Mobile clients
    (diego) request `Accept: application/json` and get it in the body.
    """
    user_row = await db.execute(select(User).where(User.email == body.email))
    user = user_row.scalar_one_or_none()
    if not user:
        # Generic error — don't reveal whether the email is registered.
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired code")

    token_row = await db.execute(
        select(LoginToken).where(
            LoginToken.user_id == user.id,
            LoginToken.token == body.code,
        )
    )
    login_token = token_row.scalar_one_or_none()
    if not login_token or login_token.used or datetime.utcnow() > login_token.expires_at:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired code")

    login_token.used = True
    await db.commit()
    await db.refresh(user)

    jwt_token = create_access_token(user.id, user.email, user.role)

    # Content negotiation: diego sets `Accept: application/json`; maps does not.
    wants_json = accept is not None and "application/json" in accept.lower()
    if wants_json:
        return VerifyCodeResponse(access_token=jwt_token, user=UserOut.model_validate(user))

    response.set_cookie(
        key=COOKIE_NAME,
        value=jwt_token,
        max_age=settings.JWT_EXPIRE_MINUTES * 60,
        httponly=True,
        secure=settings.APP_ENV == "production",
        samesite="lax",
        path="/",
    )
    return {"access_token": jwt_token, "token_type": "bearer"}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response):
    response.delete_cookie(key=COOKIE_NAME, path="/")


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return user
