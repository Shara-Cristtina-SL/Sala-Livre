
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.repositories.user_repository import (
    create_user,
    get_user_by_email,
)
from app.schemas.user import UserCreate, UserLogin


class EmailAlreadyRegisteredError(Exception):
    """Indica que o e-mail já está cadastrado."""


class InvalidCredentialsError(Exception):
    """Indica que as credenciais de acesso são inválidas."""


def register_user(db: Session, user_data: UserCreate) -> User:
    existing_user = get_user_by_email(db, str(user_data.email))

    if existing_user is not None:
        raise EmailAlreadyRegisteredError

    user = User(
        name=user_data.name,
        email=str(user_data.email),
        password_hash=hash_password(user_data.password),
        role="user",
        is_active=True,
    )

    create_user(db, user)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise EmailAlreadyRegisteredError from exc

    return user


def authenticate_user(db: Session, credentials: UserLogin) -> dict:
    user = get_user_by_email(db, str(credentials.email))

    if (
        user is None
        or not user.is_active
        or not verify_password(credentials.password, user.password_hash)
    ):
        raise InvalidCredentialsError

    access_token = create_access_token({
        "sub": str(user.id)
    })

    return {
        "access_token": access_token,
        "token_type": "bearer",
    }

