from typing import Annotated, TypeAlias

from fastapi import Depends, Request
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import unauthorized
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User

ACCESS_TOKEN_COOKIE = "SoundSite2000_audio"
REFRESH_TOKEN_COOKIE = "SoundSite2000_refresh"

bearer_scheme = HTTPBearer(auto_error=False)
audio_cookie_scheme = APIKeyCookie(name=ACCESS_TOKEN_COOKIE, auto_error=False)
refresh_cookie_scheme = APIKeyCookie(name=REFRESH_TOKEN_COOKIE, scheme_name="RefreshCookie", auto_error=False)

DbSession: TypeAlias = Annotated[Session, Depends(get_db)]


def _require_user(db: Session, token: str | None) -> User:
    user_id = decode_access_token(token) if token else None
    user = db.get(User, user_id) if user_id else None
    if user is None:
        raise unauthorized()
    return user


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]
) -> User:
    return _require_user(db, credentials.credentials if credentials else None)


def get_audio_user(
    request: Request,
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    cookie_token: Annotated[str | None, Depends(audio_cookie_scheme)]
) -> User:
    if "authorization" in request.headers:
        return _require_user(db, credentials.credentials if credentials else None)
    return _require_user(db, cookie_token)

def get_optional_user(
    request: Request,
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User | None:
    if "authorization" not in request.headers:
        return None
    return get_current_user(db, credentials)


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]
