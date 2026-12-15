from uuid import UUID

from fastapi import APIRouter, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import ACCESS_TOKEN_COOKIE, CurrentUser, DbSession
from app.core.config import get_settings
from app.core.errors import ApiError, invalid_credentials
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.user import LoginRequest, RegisterRequest, TokenResponse, UserResponse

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


def _create_session_response(user_id: UUID, response: Response) -> TokenResponse:
    settings = get_settings()
    token = create_access_token(user_id)
    response.set_cookie(
        ACCESS_TOKEN_COOKIE,
        token,
        max_age=settings.access_token_ttl_seconds,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )
    return TokenResponse(access_token=token, expires_in=settings.access_token_ttl_seconds)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, response: Response, db: DbSession) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email))
    if not verify_password(payload.password, user.password_hash if user else None):
        raise invalid_credentials()

    return _create_session_response(user.id, response)


@router.post("/refresh", response_model=TokenResponse)
def refresh_session(response: Response, current_user: CurrentUser) -> TokenResponse:
    """Продлевает Bearer-сессию и одновременно обновляет cookie для аудио."""
    return _create_session_response(current_user.id, response)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        ACCESS_TOKEN_COOKIE,
        path="/",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )