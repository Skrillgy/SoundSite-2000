import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.core.errors import unauthorized
from app.models.refresh_session import RefreshSession

SESSION_TTL_SECONDS = 7 * 24 * 60 * 60

def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def generate_refresh_token() -> str:
    return secrets.token_urlsafe(32)

def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)

    return value.astimezone(UTC)

def create_refresh_session(
        db: Session,
        user_id: UUID
) -> tuple[str, datetime]:
    now = datetime.now(UTC)
    expires_at = now + timedelta(seconds=SESSION_TTL_SECONDS)

    token = generate_refresh_token()

    session = RefreshSession(
        user_id=user_id,
        token_hash=hash_refresh_token(token),
        created_at=now,
        expires_at=expires_at
    )

    db.add(session)

    return token, expires_at

def rotate_refresh_session(
        db: Session,
        token: str
) -> tuple[UUID, str, datetime]:
    now = datetime.now(UTC)
    new_token = generate_refresh_token()

    statement = (
        update(RefreshSession)
        .where(
            RefreshSession.token_hash == hash_refresh_token(token),
            RefreshSession.expires_at > now
        )
        .values(token_hash=hash_refresh_token(new_token))
        .returning(
            RefreshSession.user_id,
            RefreshSession.expires_at
        )
    )

    result = db.execute(statement).one_or_none()

    if result is None:
        raise unauthorized()

    return result.user_id, new_token, as_utc(result.expires_at)

def revoke_refresh_session(
        db: Session,
        token: str
) -> None:
    statement = delete(RefreshSession).where(
        RefreshSession.token_hash == hash_refresh_token(token)
    )

    db.execute(statement)