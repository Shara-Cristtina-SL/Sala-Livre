import pytest

from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.api.dependencies import get_current_admin, get_current_user
from app.database.connection import get_db
from app.api.routes import rooms

from app.services.room_service import RoomNotFoundError

def setup_client(monkeypatch):
    monkeypatch.setitem(
        app.dependency_overrides,
        get_db,
        lambda: None,
    )

    return TestClient(app)


def test_create_room_success(monkeypatch):
    client = setup_client(monkeypatch)

    admin = SimpleNamespace(
        id=1,
        name="Administrador",
        email="admin@example.com",
        role="admin",
        is_active=True,
    )

    room = SimpleNamespace(
        id=1,
        name="Sala de Reunião",
        location="Bloco A",
        capacity=10,
        is_active=True,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_admin,
        lambda: admin,
    )

    def mock_create_room(db, room_data):
        assert room_data.name == "Sala de Reunião"
        assert room_data.location == "Bloco A"
        assert room_data.capacity == 10
        return room

    monkeypatch.setattr(
        rooms,
        "create_room_service",
        mock_create_room,
    )

    response = client.post(
        "/api/v1/rooms",
        json={
            "name": "Sala de Reunião",
            "location": "Bloco A",
            "capacity": 10,
        },
    )

    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "name": "Sala de Reunião",
        "location": "Bloco A",
        "capacity": 10,
        "is_active": True,
    }


def test_create_room_forbidden_for_regular_user(monkeypatch):
    client = setup_client(monkeypatch)

    def override_get_current_user():
        return SimpleNamespace(
            id=2,
            name="Usuário Comum",
            email="user@example.com",
            role="user",
            is_active=True,
        )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        override_get_current_user,
    )

    response = client.post(
        "/api/v1/rooms",
        json={
            "name": "Sala de Reunião",
            "location": "Bloco A",
            "capacity": 10,
        },
    )

    assert response.status_code == 403
    assert response.json() == {
        "detail": "Acesso permitido apenas para administradores."
    }


def test_create_room_without_token(monkeypatch):
    client = setup_client(monkeypatch)

    response = client.post(
        "/api/v1/rooms",
        json={
            "name": "Sala de Reunião",
            "location": "Bloco A",
            "capacity": 10,
        },
    )

    assert response.status_code == 401
    assert response.json() == {
        "detail": "Credenciais de autenticação não fornecidas."
    }
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "payload",
    [
        {
            "name": "",
            "location": "Bloco A",
            "capacity": 10,
        },
        {
            "name": "   ",
            "location": "Bloco A",
            "capacity": 10,
        },
        {
            "name": "Sala de Reunião",
            "location": "",
            "capacity": 10,
        },
        {
            "name": "Sala de Reunião",
            "location": "   ",
            "capacity": 10,
        },
        {
            "name": "Sala de Reunião",
            "location": "Bloco A",
            "capacity": 0,
        },
        {
            "name": "Sala de Reunião",
            "location": "Bloco A",
            "capacity": -1,
        },
        {
            "name": "S" * 101,
            "location": "Bloco A",
            "capacity": 10,
        },
        {
            "name": "Sala de Reunião",
            "location": "L" * 151,
            "capacity": 10,
        },
        {},
    ],
)
def test_create_room_invalid_data_returns_422(monkeypatch, payload):
    client = setup_client(monkeypatch)

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_admin,
        lambda: SimpleNamespace(
            id=1,
            name="Administrador",
            email="admin@example.com",
            role="admin",
            is_active=True,
        ),
    )

    response = client.post(
        "/api/v1/rooms",
        json=payload,
    )

    assert response.status_code == 422

def test_list_rooms_as_regular_user(monkeypatch):
    client = setup_client(monkeypatch)

    user = SimpleNamespace(
        id=2,
        name="Usuário",
        email="user@example.com",
        role="user",
        is_active=True,
    )

    active_rooms = [
        SimpleNamespace(
            id=1,
            name="Sala A",
            location="Bloco A",
            capacity=10,
            is_active=True,
        )
    ]

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: user,
    )

    def mock_list_rooms(db, skip, limit, is_active):
        assert is_active is True
        return active_rooms

    monkeypatch.setattr(
        rooms,
        "list_rooms_service",
        mock_list_rooms,
    )

    response = client.get("/api/v1/rooms")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["is_active"] is True

def test_list_rooms_as_admin(monkeypatch):
    client = setup_client(monkeypatch)

    admin = SimpleNamespace(
        id=1,
        name="Administrador",
        email="admin@example.com",
        role="admin",
        is_active=True,
    )

    all_rooms = [
        SimpleNamespace(
            id=1,
            name="Sala A",
            location="Bloco A",
            capacity=10,
            is_active=True,
        ),
        SimpleNamespace(
            id=2,
            name="Sala B",
            location="Bloco B",
            capacity=5,
            is_active=False,
        ),
    ]

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: admin,
    )

    def mock_list_rooms(db, skip, limit, is_active):
        assert is_active is None
        return all_rooms

    monkeypatch.setattr(
        rooms,
        "list_rooms_service",
        mock_list_rooms,
    )

    response = client.get("/api/v1/rooms")

    assert response.status_code == 200
    assert len(response.json()) == 2

def test_list_rooms_with_pagination(monkeypatch):
    client = setup_client(monkeypatch)

    user = SimpleNamespace(
        id=2,
        name="Usuário",
        email="user@example.com",
        role="user",
        is_active=True,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: user,
    )

    def mock_list_rooms(db, skip, limit, is_active):
        assert skip == 10
        assert limit == 5
        assert is_active is True
        return []

    monkeypatch.setattr(
        rooms,
        "list_rooms_service",
        mock_list_rooms,
    )

    response = client.get("/api/v1/rooms?skip=10&limit=5")

    assert response.status_code == 200
    assert response.json() == []

@pytest.mark.parametrize(
    "params",
    [
        {"skip": -1},
        {"limit": 0},
        {"limit": 101},
    ],
)
def test_list_rooms_invalid_pagination_returns_422(monkeypatch, params):
    client = setup_client(monkeypatch)

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: SimpleNamespace(
            id=2,
            name="Usuário",
            email="user@example.com",
            role="user",
            is_active=True,
        ),
    )

    response = client.get("/api/v1/rooms", params=params)

    assert response.status_code == 422

def test_list_rooms_without_token(monkeypatch):
    client = setup_client(monkeypatch)

    response = client.get("/api/v1/rooms")

    assert response.status_code == 401
    assert response.json() == {
        "detail": "Credenciais de autenticação não fornecidas."
    }
    assert response.headers["www-authenticate"] == "Bearer"


def test_update_room_success(monkeypatch):
    client = setup_client(monkeypatch)

    admin = SimpleNamespace(
        id=1,
        name="Administrador",
        email="admin@example.com",
        role="admin",
        is_active=True,
    )

    updated_room = SimpleNamespace(
        id=1,
        name="Sala de Treinamento",
        location="Bloco B",
        capacity=20,
        is_active=True,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_admin,
        lambda: admin,
    )

    def mock_update_room(db, room_id, room_data):
        assert room_id == 1
        assert room_data.name == "Sala de Treinamento"
        assert room_data.location == "Bloco B"
        assert room_data.capacity == 20

        return updated_room

    monkeypatch.setattr(
        rooms,
        "update_room_service",
        mock_update_room,
    )

    response = client.put(
        "/api/v1/rooms/1",
        json={
            "name": "Sala de Treinamento",
            "location": "Bloco B",
            "capacity": 20,
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "name": "Sala de Treinamento",
        "location": "Bloco B",
        "capacity": 20,
        "is_active": True,
    }


def test_update_room_forbidden_for_regular_user(monkeypatch):
    client = setup_client(monkeypatch)

    user = SimpleNamespace(
        id=2,
        name="Usuário Comum",
        email="user@example.com",
        role="user",
        is_active=True,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: user,
    )

    response = client.put(
        "/api/v1/rooms/1",
        json={
            "name": "Sala Atualizada",
            "location": "Bloco B",
            "capacity": 20,
        },
    )

    assert response.status_code == 403
    assert response.json() == {
        "detail": "Acesso permitido apenas para administradores."
    }


def test_update_room_without_token(monkeypatch):
    client = setup_client(monkeypatch)

    response = client.put(
        "/api/v1/rooms/1",
        json={
            "name": "Sala Atualizada",
            "location": "Bloco B",
            "capacity": 20,
        },
    )

    assert response.status_code == 401
    assert response.json() == {
        "detail": "Credenciais de autenticação não fornecidas."
    }
    assert response.headers["www-authenticate"] == "Bearer"


def test_update_room_not_found(monkeypatch):
    client = setup_client(monkeypatch)

    admin = SimpleNamespace(
        id=1,
        name="Administrador",
        email="admin@example.com",
        role="admin",
        is_active=True,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_admin,
        lambda: admin,
    )

    def mock_update_room(db, room_id, room_data):
        raise RoomNotFoundError("Sala não encontrada.")

    monkeypatch.setattr(
        rooms,
        "update_room_service",
        mock_update_room,
    )

    response = client.put(
        "/api/v1/rooms/999",
        json={
            "name": "Sala Atualizada",
            "location": "Bloco B",
            "capacity": 20,
        },
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Sala não encontrada."
    }


@pytest.mark.parametrize(
    "payload",
    [
        {
            "name": "",
            "location": "Bloco A",
            "capacity": 10,
        },
        {
            "name": "   ",
            "location": "Bloco A",
            "capacity": 10,
        },
        {
            "name": "Sala A",
            "location": "",
            "capacity": 10,
        },
        {
            "name": "Sala A",
            "location": "   ",
            "capacity": 10,
        },
        {
            "name": "Sala A",
            "location": "Bloco A",
            "capacity": 0,
        },
        {
            "name": "Sala A",
            "location": "Bloco A",
            "capacity": -1,
        },
        {
            "name": "S" * 101,
            "location": "Bloco A",
            "capacity": 10,
        },
        {
            "name": "Sala A",
            "location": "L" * 151,
            "capacity": 10,
        },
        {},
    ],
)
def test_update_room_invalid_data_returns_422(monkeypatch, payload):
    client = setup_client(monkeypatch)

    admin = SimpleNamespace(
        id=1,
        name="Administrador",
        email="admin@example.com",
        role="admin",
        is_active=True,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_admin,
        lambda: admin,
    )

    response = client.put(
        "/api/v1/rooms/1",
        json=payload,
    )

    assert response.status_code == 422


def test_update_room_invalid_id_returns_422(monkeypatch):
    client = setup_client(monkeypatch)

    admin = SimpleNamespace(
        id=1,
        name="Administrador",
        email="admin@example.com",
        role="admin",
        is_active=True,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_admin,
        lambda: admin,
    )

    response = client.put(
        "/api/v1/rooms/abc",
        json={
            "name": "Sala Atualizada",
            "location": "Bloco B",
            "capacity": 20,
        },
    )

    assert response.status_code == 422


def test_update_room_status_deactivates_room(monkeypatch):
    client = setup_client(monkeypatch)

    admin = SimpleNamespace(
        id=1,
        name="Administrador",
        email="admin@example.com",
        role="admin",
        is_active=True,
    )

    updated_room = SimpleNamespace(
        id=1,
        name="Sala de Reunião",
        location="Bloco A",
        capacity=10,
        is_active=False,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_admin,
        lambda: admin,
    )

    def mock_update_room_status(db, room_id, status_data):
        assert room_id == 1
        assert status_data.is_active is False
        return updated_room

    monkeypatch.setattr(
        rooms,
        "update_room_status_service",
        mock_update_room_status,
    )

    response = client.patch(
        "/api/v1/rooms/1/status",
        json={"is_active": False},
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "name": "Sala de Reunião",
        "location": "Bloco A",
        "capacity": 10,
        "is_active": False,
    }


def test_update_room_status_activates_room(monkeypatch):
    client = setup_client(monkeypatch)

    admin = SimpleNamespace(
        id=1,
        name="Administrador",
        email="admin@example.com",
        role="admin",
        is_active=True,
    )

    updated_room = SimpleNamespace(
        id=1,
        name="Sala de Reunião",
        location="Bloco A",
        capacity=10,
        is_active=True,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_admin,
        lambda: admin,
    )

    def mock_update_room_status(db, room_id, status_data):
        assert room_id == 1
        assert status_data.is_active is True
        return updated_room

    monkeypatch.setattr(
        rooms,
        "update_room_status_service",
        mock_update_room_status,
    )

    response = client.patch(
        "/api/v1/rooms/1/status",
        json={"is_active": True},
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is True



def test_update_room_status_forbidden_for_regular_user(monkeypatch):
    client = setup_client(monkeypatch)

    user = SimpleNamespace(
        id=2,
        name="Usuário Comum",
        email="user@example.com",
        role="user",
        is_active=True,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: user,
    )

    response = client.patch(
        "/api/v1/rooms/1/status",
        json={"is_active": False},
    )

    assert response.status_code == 403
    assert response.json() == {
        "detail": "Acesso permitido apenas para administradores."
    }



def test_update_room_status_without_token(monkeypatch):
    client = setup_client(monkeypatch)

    response = client.patch(
        "/api/v1/rooms/1/status",
        json={"is_active": False},
    )

    assert response.status_code == 401
    assert response.json() == {
        "detail": "Credenciais de autenticação não fornecidas."
    }
    assert response.headers["www-authenticate"] == "Bearer"



def test_update_room_status_not_found(monkeypatch):
    client = setup_client(monkeypatch)

    admin = SimpleNamespace(
        id=1,
        name="Administrador",
        email="admin@example.com",
        role="admin",
        is_active=True,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_admin,
        lambda: admin,
    )

    def mock_update_room_status(db, room_id, status_data):
        raise RoomNotFoundError("Sala não encontrada.")

    monkeypatch.setattr(
        rooms,
        "update_room_status_service",
        mock_update_room_status,
    )

    response = client.patch(
        "/api/v1/rooms/999/status",
        json={"is_active": False},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Sala não encontrada."
    }



@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"is_active": "inativo"},
        {"is_active": 1},
    ],
)
def test_update_room_status_invalid_data_returns_422(
    monkeypatch,
    payload,
):
    client = setup_client(monkeypatch)

    admin = SimpleNamespace(
        id=1,
        name="Administrador",
        email="admin@example.com",
        role="admin",
        is_active=True,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_admin,
        lambda: admin,
    )

    response = client.patch(
        "/api/v1/rooms/1/status",
        json=payload,
    )

    assert response.status_code == 422



def test_update_room_status_invalid_id_returns_422(monkeypatch):
    client = setup_client(monkeypatch)

    admin = SimpleNamespace(
        id=1,
        name="Administrador",
        email="admin@example.com",
        role="admin",
        is_active=True,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_admin,
        lambda: admin,
    )

    response = client.patch(
        "/api/v1/rooms/abc/status",
        json={"is_active": False},
    )

    assert response.status_code == 422
