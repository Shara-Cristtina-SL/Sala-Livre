
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.api.dependencies import get_current_user
from app.api import dependencies
from app.core.security import create_access_token

from datetime import timedelta
import pytest

def test_get_me_without_token():
    client = TestClient(app)

    response = client.get("/api/v1/users/me")

    assert response.status_code == 401
    assert response.json() == {
        "detail": "Credenciais de autenticação não fornecidas."
    }


def test_get_me_returns_current_user(monkeypatch):
    current_user = SimpleNamespace(
        id=1,
        name="Usuário de Teste",
        email="teste@example.com",
        password_hash="hash_que_nao_deve_ser_exposto",
        role="user",
        is_active=True,
    )

    def override_get_current_user():
        return current_user

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        override_get_current_user,
    )

    client = TestClient(app)
    response = client.get("/api/v1/users/me")

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "name": "Usuário de Teste",
        "email": "teste@example.com",
        "role": "user",
        "is_active": True,
    }

    assert "password_hash" not in response.json()


def test_get_me_with_valid_token(monkeypatch):
    current_user = SimpleNamespace(
        id=10,
        name="Usuário Autenticado",
        email="autenticado@example.com",
        password_hash="hash_da_senha",
        role="user",
        is_active=True,
    )

    def mock_get_user_by_id(db, user_id):
        if user_id == current_user.id:
            return current_user
        return None

    monkeypatch.setattr(
        dependencies,
        "get_user_by_id",
        mock_get_user_by_id,
    )

    token = create_access_token({
        "sub": str(current_user.id)
    })

    client = TestClient(app)

    response = client.get(
        "/api/v1/users/me",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": 10,
        "name": "Usuário Autenticado",
        "email": "autenticado@example.com",
        "role": "user",
        "is_active": True,
    }

    assert "password_hash" not in response.json()

@pytest.mark.parametrize("token_type", ["invalid", "expired"])
def test_get_me_rejects_invalid_or_expired_token(token_type):
    if token_type == "invalid":
        token = "token-invalido"
    else:
        token = create_access_token(
            {"sub": "10"},
            expires_delta=timedelta(seconds=-60),
        )

    response = TestClient(app).get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
    assert response.json() == {
        "detail": "Token inválido ou expirado."
    }
    assert response.headers["www-authenticate"] == "Bearer"