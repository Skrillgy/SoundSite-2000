from fastapi import APIRouter, status
from sqlalchemy.exc import IntegrityError

from app.api.deps import DbSession
from app.core.errors import ApiError
from app.core.security import hash_password
from app.models.user import User
from app.schemas.user import RegisterRequest, UserResponse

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
