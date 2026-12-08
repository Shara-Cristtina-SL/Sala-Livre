
from unittest.mock import MagicMock

import pytest

from app.models.user import User

from app.services import auth_service

from sqlalchemy.exc import IntegrityError

from app.schemas.user import UserCreate
from app.schemas.user import UserLogin


def test_register_user_success(monkeypatch):
    # Arrange: prepara os dados e simula a busca por e-mail
    db = MagicMock()

    user_data = UserCreate(
        name="Shara",
        email="shara@example.com",
        password="SenhaSegura123",
    )

    monkeypatch.setattr(
        auth_service,
        "get_user_by_email",
        lambda db, email: None,
    )

    monkeypatch.setattr(
        auth_service,
        "hash_password",
        lambda password: "hash_simulado",
    )

    # Act: executa o cadastro
    created_user = auth_service.register_user(db, user_data)

    # Assert: verifica o resultado
    assert isinstance(created_user, User)
    assert created_user.name == "Shara"
    assert created_user.email == "shara@example.com"

    # A senha original não deve ser armazenada
    assert created_user.password_hash == "hash_simulado"
    assert created_user.password_hash != user_data.password

    # Valores definidos pelo servidor
    assert created_user.role == "user"
    assert created_user.is_active is True

    # Verifica as operações da sessão
    db.add.assert_called_once_with(created_user)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(created_user)


def test_register_user_email_already_exists(monkeypatch):
    # Arrange
    db = MagicMock()

    user_data = UserCreate(
        name="Shara",
        email="shara@example.com",
        password="SenhaSegura123",
    )

    existing_user = User(id=1, name="Outro usuário")

    monkeypatch.setattr(
        auth_service,
        "get_user_by_email",
        lambda db, email: existing_user,
    )

    hash_mock = MagicMock()
    monkeypatch.setattr(auth_service, "hash_password", hash_mock)

    # Act / Assert
    with pytest.raises(auth_service.EmailAlreadyRegisteredError):
        auth_service.register_user(db, user_data)

    # Não deve gerar hash nem tentar cadastrar novamente
    hash_mock.assert_not_called()
    db.add.assert_not_called()
    db.commit.assert_not_called()

def test_register_user_rolls_back_on_integrity_error(monkeypatch):
    # Arrange
    db = MagicMock()

    user_data = UserCreate(
        name="Shara",
        email="shara@example.com",
        password="SenhaSegura123",
    )

    monkeypatch.setattr(
        auth_service,
        "get_user_by_email",
        lambda db, email: None,
    )

    monkeypatch.setattr(
        auth_service,
        "hash_password",
        lambda password: "hash_simulado",
    )

    # Simula uma falha ao confirmar a transação
    db.commit.side_effect = IntegrityError(
        "INSERT INTO users",
        {},
        Exception("Violação de restrição unique"),
    )

    # Act / Assert
    with pytest.raises(auth_service.EmailAlreadyRegisteredError):
        auth_service.register_user(db, user_data)

    # Verifica se a transação foi revertida
    db.rollback.assert_called_once()

    # O usuário chegou a ser adicionado à sessão
    db.add.assert_called_once()

    # O refresh não deve acontecer após a falha
    db.refresh.assert_not_called()

def test_authenticate_user_success(monkeypatch):
    # Arrange
    db = MagicMock()

    user = User(
        id=1,
        name="Shara",
        email="shara@example.com",
        password_hash="hash_simulado",
        role="user",
        is_active=True,
    )

    credentials = UserLogin(
        email="shara@example.com",
        password="SenhaSegura123",
    )

    monkeypatch.setattr(
        auth_service,
        "get_user_by_email",
        lambda db, email: user,
    )

    verify_mock = MagicMock(return_value=True)
    monkeypatch.setattr(
        auth_service,
        "verify_password",
        verify_mock,
    )

    token_mock = MagicMock(return_value="token_jwt_simulado")
    monkeypatch.setattr(
        auth_service,
        "create_access_token",
        token_mock,
    )

    # Act
    result = auth_service.authenticate_user(db, credentials)

    # Assert
    assert result == {
        "access_token": "token_jwt_simulado",
        "token_type": "bearer",
    }

    verify_mock.assert_called_once_with(
        credentials.password,
        user.password_hash,
    )

    token_mock.assert_called_once_with({
        "sub": str(user.id)
    })


def test_authenticate_user_not_found(monkeypatch):
    db = MagicMock()

    credentials = UserLogin(
        email="inexistente@example.com",
        password="SenhaSegura123",
    )

    monkeypatch.setattr(
        auth_service,
        "get_user_by_email",
        lambda db, email: None,
    )

    verify_mock = MagicMock()
    token_mock = MagicMock()

    monkeypatch.setattr(auth_service, "verify_password", verify_mock)
    monkeypatch.setattr(auth_service, "create_access_token", token_mock)

    with pytest.raises(auth_service.InvalidCredentialsError):
        auth_service.authenticate_user(db, credentials)

    verify_mock.assert_not_called()
    token_mock.assert_not_called()


def test_authenticate_user_wrong_password(monkeypatch):
    db = MagicMock()

    user = User(
        id=1,
        name="Shara",
        email="shara@example.com",
        password_hash="hash_simulado",
        role="user",
        is_active=True,
    )

    credentials = UserLogin(
        email="shara@example.com",
        password="SenhaErrada123",
    )

    monkeypatch.setattr(
        auth_service,
        "get_user_by_email",
        lambda db, email: user,
    )

    monkeypatch.setattr(
        auth_service,
        "verify_password",
        lambda password, hashed_password: False,
    )

    token_mock = MagicMock()
    monkeypatch.setattr(auth_service, "create_access_token", token_mock)

    with pytest.raises(auth_service.InvalidCredentialsError):
        auth_service.authenticate_user(db, credentials)

    token_mock.assert_not_called()


def test_authenticate_user_inactive_user(monkeypatch):
    db = MagicMock()

    user = User(
        id=1,
        name="Shara",
        email="shara@example.com",
        password_hash="hash_simulado",
        role="user",
        is_active=False,
    )

    credentials = UserLogin(
        email="shara@example.com",
        password="SenhaSegura123",
    )

    monkeypatch.setattr(
        auth_service,
        "get_user_by_email",
        lambda db, email: user,
    )

    verify_mock = MagicMock()
    token_mock = MagicMock()

    monkeypatch.setattr(auth_service, "verify_password", verify_mock)
    monkeypatch.setattr(auth_service, "create_access_token", token_mock)

    with pytest.raises(auth_service.InvalidCredentialsError):
        auth_service.authenticate_user(db, credentials)

    verify_mock.assert_not_called()
    token_mock.assert_not_called()
