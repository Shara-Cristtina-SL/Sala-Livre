
from unittest.mock import MagicMock

from app.models.user import User
from app.repositories.user_repository import (
    create_user,
    get_user_by_email,
)


def test_get_user_by_email_returns_user():
    db = MagicMock()

    expected_user = User(
        name="Usuário de Teste",
        email="teste@example.com",
        password_hash="hash_da_senha",
        role="user",
        is_active=True,
    )

    db.scalar.return_value = expected_user

    result = get_user_by_email(db, "teste@example.com")

    assert result is expected_user
    db.scalar.assert_called_once()


def test_get_user_by_email_returns_none_when_not_found():
    db = MagicMock()
    db.scalar.return_value = None

    result = get_user_by_email(db, "inexistente@example.com")

    assert result is None
    db.scalar.assert_called_once()


def test_create_user_adds_user_to_session():
    db = MagicMock()

    user = User(
        name="Novo Usuário",
        email="novo@example.com",
        password_hash="hash_da_senha",
        role="user",
        is_active=True,
    )

    result = create_user(db, user)

    assert result is user
    db.add.assert_called_once_with(user)
    db.commit.assert_not_called()
