from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.database.connection import get_db
from app.core.security import create_access_token, hash_password
from app.models.user import User
from app.models.room import Room


def test_create_room_with_real_admin_and_database(db_session):
    admin = User(
        name="Administrador de Teste",
        email="admin.integration@example.com",
        password_hash=hash_password("SenhaTeste123"),
        role="admin",
        is_active=True,
    )

    db_session.add(admin)
    db_session.flush()

    token = create_access_token({"sub": str(admin.id)})

    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/rooms",
                json={
                    "name": "Sala de Integração",
                    "location": "Bloco A",
                    "capacity": 10,
                },
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 201

    room = db_session.scalar(
        select(Room).where(Room.name == "Sala de Integração")
    )

    assert room is not None
    assert room.location == "Bloco A"
    assert room.capacity == 10
    assert room.is_active is True


def test_list_rooms_as_regular_user_returns_only_active_rooms(db_session):
    user = User(
        name="Usuário de Teste",
        email="user.integration@example.com",
        password_hash=hash_password("SenhaTeste123"),
        role="user",
        is_active=True,
    )

    db_session.add(user)

    db_session.add_all([
        Room(
            name="Sala Ativa Integração",
            location="Bloco A",
            capacity=10,
            is_active=True,
        ),
        Room(
            name="Sala Inativa Integração",
            location="Bloco B",
            capacity=8,
            is_active=False,
        ),
    ])

    db_session.flush()

    token = create_access_token({"sub": str(user.id)})

    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/v1/rooms",
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 200

    rooms = response.json()

    assert len(rooms) == 1
    assert rooms[0]["name"] == "Sala Ativa Integração"
    assert rooms[0]["is_active"] is True



def test_list_rooms_as_admin_returns_active_and_inactive_rooms(db_session):
    admin = User(
        name="Administrador de Teste",
        email="admin.list.integration@example.com",
        password_hash=hash_password("SenhaTeste123"),
        role="admin",
        is_active=True,
    )

    db_session.add(admin)

    db_session.add_all([
        Room(
            name="Sala Ativa Admin",
            location="Bloco A",
            capacity=10,
            is_active=True,
        ),
        Room(
            name="Sala Inativa Admin",
            location="Bloco B",
            capacity=8,
            is_active=False,
        ),
    ])

    db_session.flush()

    token = create_access_token({"sub": str(admin.id)})

    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/v1/rooms",
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 200

    rooms = response.json()

    assert len(rooms) == 2
    assert {room["name"] for room in rooms} == {
        "Sala Ativa Admin",
        "Sala Inativa Admin",
    }

#atualização de salas (PUT)


def test_update_room_as_admin_persists_changes(db_session):
    admin = User(
        name="Administrador de Teste",
        email="admin.update.integration@example.com",
        password_hash=hash_password("SenhaTeste123"),
        role="admin",
        is_active=True,
    )

    room = Room(
        name="Sala Original Integração",
        location="Bloco A",
        capacity=10,
        is_active=True,
    )

    db_session.add_all([admin, room])
    db_session.flush()

    token = create_access_token({"sub": str(admin.id)})

    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.put(
                f"/api/v1/rooms/{room.id}",
                json={
                    "name": "Sala Atualizada Integração",
                    "location": "Bloco C",
                    "capacity": 20,
                },
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 200
    assert response.json()["name"] == "Sala Atualizada Integração"

    db_session.expire_all()
    updated_room = db_session.get(Room, room.id)

    assert updated_room is not None
    assert updated_room.location == "Bloco C"
    assert updated_room.capacity == 20


def test_update_room_not_found_returns_404(db_session):
    admin = User(
        name="Administrador de Teste",
        email="admin.notfound.integration@example.com",
        password_hash=hash_password("SenhaTeste123"),
        role="admin",
        is_active=True,
    )

    db_session.add(admin)
    db_session.flush()

    token = create_access_token({"sub": str(admin.id)})

    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.put(
                "/api/v1/rooms/999999",
                json={
                    "name": "Sala Atualizada",
                    "location": "Bloco B",
                    "capacity": 20,
                },
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Sala não encontrada."
    }

#alteração de status (PATCH)

def test_update_room_status_deactivates_room(db_session):
    admin = User(
        name="Administrador de Teste",
        email="admin.deactivate.integration@example.com",
        password_hash=hash_password("SenhaTeste123"),
        role="admin",
        is_active=True,
    )

    room = Room(
        name="Sala para Desativar",
        location="Bloco A",
        capacity=10,
        is_active=True,
    )

    db_session.add_all([admin, room])
    db_session.flush()

    token = create_access_token({"sub": str(admin.id)})

    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.patch(
                f"/api/v1/rooms/{room.id}/status",
                json={"is_active": False},
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 200
    assert response.json()["is_active"] is False

    db_session.expire_all()
    updated_room = db_session.get(Room, room.id)

    assert updated_room is not None
    assert updated_room.is_active is False


def test_update_room_status_activates_room(db_session):
    admin = User(
        name="Administrador de Teste",
        email="admin.activate.integration@example.com",
        password_hash=hash_password("SenhaTeste123"),
        role="admin",
        is_active=True,
    )

    room = Room(
        name="Sala para Ativar",
        location="Bloco A",
        capacity=10,
        is_active=False,
    )

    db_session.add_all([admin, room])
    db_session.flush()

    token = create_access_token({"sub": str(admin.id)})

    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.patch(
                f"/api/v1/rooms/{room.id}/status",
                json={"is_active": True},
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 200
    assert response.json()["is_active"] is True

    db_session.expire_all()
    updated_room = db_session.get(Room, room.id)

    assert updated_room is not None
    assert updated_room.is_active is True

def test_regular_user_cannot_create_room(db_session):
    user = User(
        name="Usuário de Teste",
        email="user.forbidden.integration@example.com",
        password_hash=hash_password("SenhaTeste123"),
        role="user",
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()

    token = create_access_token({"sub": str(user.id)})

    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/rooms",
                json={
                    "name": "Sala Não Autorizada",
                    "location": "Bloco A",
                    "capacity": 10,
                },
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 403

def test_list_rooms_without_token_returns_401(db_session):
    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.get("/api/v1/rooms")
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 401

def test_list_rooms_applies_pagination(db_session):
    user = User(
        name="Usuário de Paginação",
        email="user.pagination.integration@example.com",
        password_hash=hash_password("SenhaTeste123"),
        role="user",
        is_active=True,
    )

    rooms = [
        Room(
            name=f"Sala Paginação {i}",
            location="Bloco A",
            capacity=10,
            is_active=True,
        )
        for i in range(1, 4)
    ]

    db_session.add(user)
    db_session.add_all(rooms)
    db_session.flush()

    token = create_access_token({"sub": str(user.id)})

    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/v1/rooms?skip=1&limit=2",
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 200

    result = response.json()

    assert len(result) == 2
    assert [room["name"] for room in result] == [
        "Sala Paginação 2",
        "Sala Paginação 3",
    ]


def test_create_room_without_token_returns_401(db_session):
    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/rooms",
                json={
                    "name": "Sala Sem Token",
                    "location": "Bloco A",
                    "capacity": 10,
                },
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 401


def test_regular_user_cannot_update_room(db_session):
    user = User(
        name="Usuário",
        email="user.put.integration@example.com",
        password_hash=hash_password("SenhaTeste123"),
        role="user",
        is_active=True,
    )
    room = Room(
        name="Sala Original",
        location="Bloco A",
        capacity=10,
        is_active=True,
    )

    db_session.add_all([user, room])
    db_session.flush()

    token = create_access_token({"sub": str(user.id)})
    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.put(
                f"/api/v1/rooms/{room.id}",
                json={
                    "name": "Sala Modificada",
                    "location": "Bloco B",
                    "capacity": 20,
                },
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 403


def test_regular_user_cannot_update_room_status(db_session):
    user = User(
        name="Usuário",
        email="user.patch.integration@example.com",
        password_hash=hash_password("SenhaTeste123"),
        role="user",
        is_active=True,
    )
    room = Room(
        name="Sala Original",
        location="Bloco A",
        capacity=10,
        is_active=True,
    )

    db_session.add_all([user, room])
    db_session.flush()

    token = create_access_token({"sub": str(user.id)})
    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.patch(
                f"/api/v1/rooms/{room.id}/status",
                json={"is_active": False},
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 403


def test_update_room_status_not_found_returns_404(db_session):
    admin = User(
        name="Administrador",
        email="admin.patch.notfound@example.com",
        password_hash=hash_password("SenhaTeste123"),
        role="admin",
        is_active=True,
    )

    db_session.add(admin)
    db_session.flush()

    token = create_access_token({"sub": str(admin.id)})
    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.patch(
                "/api/v1/rooms/999999/status",
                json={"is_active": False},
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 404


def test_inactive_user_cannot_list_rooms(db_session):
    user = User(
        name="Usuário Inativo",
        email="user.inactive.integration@example.com",
        password_hash=hash_password("SenhaTeste123"),
        role="user",
        is_active=False,
    )

    db_session.add(user)
    db_session.flush()

    token = create_access_token({"sub": str(user.id)})
    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/v1/rooms",
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 401


def test_list_rooms_with_invalid_token_returns_401(db_session):
    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/v1/rooms",
                headers={"Authorization": "Bearer token-invalido"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 401


def test_deactivated_room_is_hidden_from_regular_user(db_session):
    user = User(
        name="Usuário",
        email="user.hidden.integration@example.com",
        password_hash=hash_password("SenhaTeste123"),
        role="user",
        is_active=True,
    )
    room = Room(
        name="Sala Desativada",
        location="Bloco A",
        capacity=10,
        is_active=False,
    )

    db_session.add_all([user, room])
    db_session.flush()

    token = create_access_token({"sub": str(user.id)})
    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/v1/rooms",
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 200
    assert all(
        item["name"] != "Sala Desativada"
        for item in response.json()
    )


def test_admin_can_list_deactivated_room(db_session):
    admin = User(
        name="Administrador",
        email="admin.inactive.room@example.com",
        password_hash=hash_password("SenhaTeste123"),
        role="admin",
        is_active=True,
    )
    room = Room(
        name="Sala Desativada Admin",
        location="Bloco A",
        capacity=10,
        is_active=False,
    )

    db_session.add_all([admin, room])
    db_session.flush()

    token = create_access_token({"sub": str(admin.id)})
    app.dependency_overrides[get_db] = lambda: db_session

    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/v1/rooms",
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 200
    assert any(
        item["name"] == "Sala Desativada Admin"
        and item["is_active"] is False
        for item in response.json()
    )
