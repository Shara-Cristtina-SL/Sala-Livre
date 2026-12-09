
from types import SimpleNamespace
from unittest.mock import Mock

import jwt
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.api.dependencies import get_current_user
from app.api.dependencies import get_current_admin

def make_credentials(token: str = "valid-token"):
    return HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=token,
    )


def test_get_current_user_without_credentials():
    db = Mock()

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(credentials=None, db=db)

    assert exc_info.value.status_code == 401
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}


@pytest.mark.parametrize(
    "token_error",
    [
        jwt.InvalidTokenError,
        jwt.ExpiredSignatureError,
    ],
)
def test_get_current_user_with_invalid_or_expired_token(
    monkeypatch,
    token_error,
):
    def mock_decode_access_token(token):
        raise token_error("Token inválido.")

    monkeypatch.setattr(
        "app.api.dependencies.decode_access_token",
        mock_decode_access_token,
    )

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(
            credentials=make_credentials(),
            db=Mock(),
        )

    assert exc_info.value.status_code == 401


@pytest.mark.parametrize(
    "subject",
    [
        None,       # Ausente
        123,        # Tipo diferente de string
        "abc",      # Não é um ID numérico
        "0",        # ID inválido
        "-1",       # ID negativo
    ],
)
def test_get_current_user_with_invalid_subject(monkeypatch, subject):
    monkeypatch.setattr(
        "app.api.dependencies.decode_access_token",
        lambda token: {"sub": subject},
    )

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(
            credentials=make_credentials(),
            db=Mock(),
        )

    assert exc_info.value.status_code == 401


def test_get_current_user_when_user_does_not_exist(monkeypatch):
    monkeypatch.setattr(
        "app.api.dependencies.decode_access_token",
        lambda token: {"sub": "1"},
    )

    monkeypatch.setattr(
        "app.api.dependencies.get_user_by_id",
        lambda db, user_id: None,
    )

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(
            credentials=make_credentials(),
            db=Mock(),
        )

    assert exc_info.value.status_code == 401


def test_get_current_user_when_user_is_inactive(monkeypatch):
    inactive_user = SimpleNamespace(
        id=1,
        is_active=False,
    )

    monkeypatch.setattr(
        "app.api.dependencies.decode_access_token",
        lambda token: {"sub": "1"},
    )

    monkeypatch.setattr(
        "app.api.dependencies.get_user_by_id",
        lambda db, user_id: inactive_user,
    )

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(
            credentials=make_credentials(),
            db=Mock(),
        )

    assert exc_info.value.status_code == 401


def test_get_current_user_returns_active_user(monkeypatch):
    active_user = SimpleNamespace(
        id=1,
        is_active=True,
    )

    monkeypatch.setattr(
        "app.api.dependencies.decode_access_token",
        lambda token: {"sub": "1"},
    )

    repository_mock = Mock(return_value=active_user)

    monkeypatch.setattr(
        "app.api.dependencies.get_user_by_id",
        repository_mock,
    )

    result = get_current_user(
        credentials=make_credentials(),
        db=Mock(),
    )

    assert result is active_user
    repository_mock.assert_called_once()
    assert repository_mock.call_args.args[1] == 1

def test_get_current_admin_returns_admin_user():
    admin = SimpleNamespace(
        id=1,
        name="Administrador",
        email="admin@example.com",
        role="admin",
        is_active=True,
    )

    result = get_current_admin(current_user=admin)

    assert result is admin


def test_get_current_admin_rejects_regular_user():
    user = SimpleNamespace(
        id=2,
        name="Usuário",
        email="user@example.com",
        role="user",
        is_active=True,
    )

    with pytest.raises(HTTPException) as exc_info:
        get_current_admin(current_user=user)

    assert exc_info.value.status_code == 403
    assert exc_info.value.detail == (
        "Acesso permitido apenas para administradores."
    )
