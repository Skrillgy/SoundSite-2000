from fastapi import APIRouter, status
from sqlalchemy.exc import IntegrityError

from app.api.deps import DbSession
from app.core.errors import ApiError
from app.core.security import hash_password
from app.models.user import User
from app.schemas.user import RegisterRequest, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: DbSession) -> User:
    user = User(email=payload.email, password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "email_already_registered", "Этот email уже зарегистрирован") from None
    return user
