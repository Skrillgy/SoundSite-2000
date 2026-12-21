from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import (ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE, DbSession, refresh_cookie_scheme)
from app.core.config import get_settings
from app.core.errors import ApiError, invalid_credentials, unauthorized
from app.core.refresh_sessions import (create_refresh_session, rotate_refresh_session, revoke_refresh_session)
from app.core.security import (create_access_token, hash_password, verify_password)
from app.models.user import User
from app.schemas.track import CatalogErrorResponse
from app.schemas.user import (LoginRequest, RegisterRequest, TokenResponse, UserResponse)

router = APIRouter(prefix="/auth", tags=["auth"])

# Unique index on users.email: created by the model (unique=True, index=True)
# and by the 0002_create_users migration.
EMAIL_UNIQUE_INDEX = "ix_users_email"
POSTGRES_UNIQUE_VIOLATION = "23505"


def is_email_unique_violation(exc: IntegrityError) -> bool:
    orig = exc.orig
    # PostgreSQL (psycopg): match the SQLSTATE and the exact constraint name.
    if getattr(orig, "sqlstate", None) == POSTGRES_UNIQUE_VIOLATION:
        diag = getattr(orig, "diag", None)
        return getattr(diag, "constraint_name", None) == EMAIL_UNIQUE_INDEX
    # SQLite (tests): no constraint name, the message names the column.
    if getattr(orig, "sqlite_errorname", None) == "SQLITE_CONSTRAINT_UNIQUE":
        return "users.email" in str(orig)
    return False


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: DbSession) -> User:
    user = User(email=payload.email, password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if is_email_unique_violation(exc):
            raise ApiError(409, "EMAIL_ALREADY_EXISTS", "Этот email уже зарегистрирован") from None
        raise
    return user


def _create_session_response(user_id: UUID, refresh_token: str, expires_at: datetime, response: Response, db: DbSession) -> TokenResponse:
    settings = get_settings()

    now = datetime.now(UTC).replace(microsecond=0)
    remaining_seconds = int((expires_at - now).total_seconds())

    if remaining_seconds <= 0:
        raise unauthorized()

    access_ttl = min(settings.access_token_ttl_seconds, 3600, remaining_seconds)

    access_token = create_access_token(user_id, ttl_seconds=access_ttl, now=now)

    db.commit()

    response.set_cookie(
        ACCESS_TOKEN_COOKIE,
        access_token,
        max_age=access_ttl,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/"
    )

    response.set_cookie(
        REFRESH_TOKEN_COOKIE,
        refresh_token,
        max_age=remaining_seconds,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/api/v1/auth"
    )

    response.headers["Cache-Control"] = "no-store"

    return TokenResponse(access_token=access_token, expires_in=access_ttl)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, response: Response, db: DbSession) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email))

    if not verify_password(payload.password, user.password_hash if user else None):
        raise invalid_credentials()

    refresh_token, expires_at = create_refresh_session(db, user.id)

    return _create_session_response(user.id, refresh_token, expires_at, response, db)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Продлить сессию",
    responses={
        401: {
            "model": CatalogErrorResponse,
            "description": "Сессия недействительна (UNAUTHORIZED)"
        },
        500: {
            "model": CatalogErrorResponse,
            "description": "Внутренняя ошибка сервера (INTERNAL_ERROR)"
        }
    }
)
def refresh_session(
    response: Response,
    db: DbSession,
    refresh_token: Annotated[str | None, Depends(refresh_cookie_scheme)]
) -> TokenResponse:
    if not refresh_token:
        raise unauthorized()

    user_id, new_token, expires_at = rotate_refresh_session(db, refresh_token)

    return _create_session_response(user_id, new_token, expires_at, response, db)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: DbSession) -> None:
    settings = get_settings()

    refresh_token = request.cookies.get(REFRESH_TOKEN_COOKIE)

    if refresh_token:
        revoke_refresh_session(db, refresh_token)
        db.commit()

    response.delete_cookie(
        ACCESS_TOKEN_COOKIE,
        path="/",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax"
    )

    response.delete_cookie(
        REFRESH_TOKEN_COOKIE,
        path="/api/v1/auth",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax"
    )