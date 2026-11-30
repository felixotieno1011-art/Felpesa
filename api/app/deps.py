"""Request dependencies: current user, admin gate."""
import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.redis import get_redis_client
from app.core.security import decode_token
from app.models import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def get_current_user(
    db: SessionDep,
    token: Annotated[str | None, Depends(oauth2_scheme)],
) -> User:
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_token(token)
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from e

    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Invalid token type")
    sub = payload.get("sub")
    try:
        sub = uuid.UUID(str(sub))
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid token payload")

    sid = payload.get("sid")
    if sid and await get_redis_client().exists(f"revoked:sid:{sid}"):
        raise HTTPException(status_code=401, detail="Session revoked")
    user = await db.get(User, sub)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin required")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


async def get_session_id(
    token: Annotated[str | None, Depends(oauth2_scheme)],
) -> uuid.UUID | None:
    if not token:
        return None
    try:
        sid = decode_token(token).get("sid")
        return uuid.UUID(str(sid)) if sid else None
    except (JWTError, ValueError):
        return None


SessionIdDep = Annotated[uuid.UUID | None, Depends(get_session_id)]
