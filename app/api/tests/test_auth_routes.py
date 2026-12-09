
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.database.connection import get_db
from app.api.routes import auth


def setup_client(monkeypatch):
    """
    Cria o cliente HTTP e substitui a dependência do banco
    para evitar acesso ao PostgreSQL durante os testes das rotas.
    """
    monkeypatch.setitem(
        app.dependency_overrides,
        get_db,
        lambda: None,
    )

    return TestClient(app)


def test_register_user_success(monkeypatch):
    client = setup_client(monkeypatch)

    user = SimpleNamespace(
        id=1,
        name="Usuário de Teste",
        email="teste@example.com",
        password_hash="hash_da_senha",
        role="user",
        is_active=True,
    )

    def mock_register_user(db, user_data):
        return user

    monkeypatch.setattr(
        auth,
        "register_user",
        mock_register_user,
    )

    response = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Usuário de Teste",
            "email": "teste@example.com",
            "password": "Senha123!",
        },
    )

    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "name": "Usuário de Teste",
        "email": "teste@example.com",
        "role": "user",
        "is_active": True,
    }
    assert "password_hash" not in response.json()


def test_register_user_email_already_exists(monkeypatch):
    client = setup_client(monkeypatch)

    def mock_register_user(db, user_data):
        raise auth.EmailAlreadyRegisteredError

    monkeypatch.setattr(
        auth,
        "register_user",
        mock_register_user,
    )

    response = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Usuário de Teste",
            "email": "teste@example.com",
            "password": "Senha123!",
        },
    )

    assert response.status_code == 409
    assert response.json() == {
        "detail": "Este e-mail já está cadastrado."
    }


def test_login_success(monkeypatch):
    client = setup_client(monkeypatch)

    expected_response = {
        "access_token": "token_de_teste",
        "token_type": "bearer",
    }

    def mock_authenticate_user(db, credentials):
        return expected_response

    monkeypatch.setattr(
        auth,
        "authenticate_user",
        mock_authenticate_user,
    )

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "teste@example.com",
            "password": "Senha123!",
        },
    )

    assert response.status_code == 200
    assert response.json() == expected_response


def test_login_invalid_credentials(monkeypatch):
    client = setup_client(monkeypatch)

    def mock_authenticate_user(db, credentials):
        raise auth.InvalidCredentialsError

    monkeypatch.setattr(
        auth,
        "authenticate_user",
        mock_authenticate_user,
    )

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "teste@example.com",
            "password": "SenhaIncorreta!",
        },
    )

    assert response.status_code == 401
    assert response.json() == {
        "detail": "E-mail ou senha inválidos."
    }
    assert response.headers["www-authenticate"] == "Bearer"


def test_register_rejects_invalid_email(monkeypatch):
    client = setup_client(monkeypatch)

    response = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Usuário de Teste",
            "email": "email-invalido",
            "password": "Senha123!",
        },
    )

    assert response.status_code == 422


def test_register_rejects_short_password(monkeypatch):
    client = setup_client(monkeypatch)

    response = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Usuário de Teste",
            "email": "teste@example.com",
            "password": "123",
        },
    )

    assert response.status_code == 422


def test_login_rejects_missing_password(monkeypatch):
    client = setup_client(monkeypatch)

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "teste@example.com",
        },
    )

    assert response.status_code == 422
