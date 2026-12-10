import pytest

from datetime import time

from types import SimpleNamespace
from fastapi.testclient import TestClient

from app.main import app
from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.api.routes import reservations

from app.services.reservation_service import (
    RoomNotFoundError,
    InactiveRoomError,
    ReservationConflictError,
    ReservationValidationError,
    ReservationLimitExceededError,
)


def setup_client(monkeypatch):
    monkeypatch.setitem(
        app.dependency_overrides,
        get_db,
        lambda: None,
    )

    return TestClient(app)


def test_create_reservation_success(monkeypatch):
    client = setup_client(monkeypatch)

    user = SimpleNamespace(
        id=2,
        name="Usuário",
        email="user@example.com",
        role="user",
        is_active=True,
    )

    reservation = SimpleNamespace(
        id=1,
        user_id=2,
        room_id=3,
        start_time="2026-12-15T10:00:00-03:00",
        end_time="2026-12-15T11:00:00-03:00",
        status="active",
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: user,
    )

    def mock_create_reservation(db, current_user, reservation_data):
        assert current_user.id == 2
        assert reservation_data.room_id == 3
        assert reservation_data.start_time.isoformat() == "2026-12-15T10:00:00-03:00"
        assert reservation_data.end_time.isoformat() == "2026-12-15T11:00:00-03:00"

        return reservation

    monkeypatch.setattr(
        reservations,
        "create_reservation_service",
        mock_create_reservation,
    )

    response = client.post(
        "/api/v1/reservations",
        json={
            "room_id": 3,
            "start_time": "2026-12-15T10:00:00-03:00",
            "end_time": "2026-12-15T11:00:00-03:00",
        },
    )

    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "user_id": 2,
        "room_id": 3,
        "start_time": "2026-12-15T10:00:00-03:00",
        "end_time": "2026-12-15T11:00:00-03:00",
        "status": "active",
    }


def test_create_reservation_without_token(monkeypatch):
    client = setup_client(monkeypatch)

    response = client.post(
        "/api/v1/reservations",
        json={
            "room_id": 3,
            "start_time": "2026-12-15T10:00:00-03:00",
            "end_time": "2026-12-15T11:00:00-03:00",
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
        {},
        {
            "room_id": 0,
            "start_time": "2026-12-15T10:00:00-03:00",
            "end_time": "2026-12-15T11:00:00-03:00",
        },
        {
            "room_id": -1,
            "start_time": "2026-12-15T10:00:00-03:00",
            "end_time": "2026-12-15T11:00:00-03:00",
        },
        {
            "room_id": 3,
            "start_time": "2026-12-15T10:00:00",
            "end_time": "2026-12-15T11:00:00-03:00",
        },
        {
            "room_id": 3,
            "start_time": "2026-12-15T10:00:00-03:00",
            "end_time": "2026-12-15T11:00:00",
        },
        {
            "room_id": 3,
            "start_time": "2026-12-15T11:00:00-03:00",
            "end_time": "2026-12-15T10:00:00-03:00",
        },
    ],
)
def test_create_reservation_invalid_data_returns_422(
    monkeypatch,
    payload,
):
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

    response = client.post(
        "/api/v1/reservations",
        json=payload,
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "exception, expected_status, expected_detail",
    [
        (
            RoomNotFoundError("Sala não encontrada."),
            404,
            "Sala não encontrada.",
        ),
        (
            InactiveRoomError("Sala inativa."),
            409,
            "Não é possível reservar uma sala inativa.",
        ),
        (
            ReservationConflictError("Horário ocupado."),
            409,
            "Já existe uma reserva para esse horário.",
        ),
        (
            ReservationValidationError("Horário inválido."),
            422,
            "Horário inválido.",
        ),
        (
            ReservationLimitExceededError("Limite atingido."),
            409,
            "O limite de reservas futuras ativas foi atingido.",
        ),
    ],
)
def test_create_reservation_service_errors(
    monkeypatch,
    exception,
    expected_status,
    expected_detail,
):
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

    def mock_create_reservation(db, current_user, reservation_data):
        raise exception

    monkeypatch.setattr(
        reservations,
        "create_reservation_service",
        mock_create_reservation,
    )

    response = client.post(
        "/api/v1/reservations",
        json={
            "room_id": 3,
            "start_time": "2026-12-15T10:00:00-03:00",
            "end_time": "2026-12-15T11:00:00-03:00",
        },
    )

    assert response.status_code == expected_status
    assert response.json() == {
        "detail": expected_detail,
    }


def test_get_my_reservations_success(monkeypatch):
    client = setup_client(monkeypatch)

    user = SimpleNamespace(
        id=2,
        name="Usuário",
        email="user@example.com",
        role="user",
        is_active=True,
    )

    reservation = SimpleNamespace(
        id=1,
        user_id=2,
        room_id=3,
        start_time="2026-12-15T10:00:00-03:00",
        end_time="2026-12-15T11:00:00-03:00",
        status="active",
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: user,
    )

    def mock_get_my_reservations(db, current_user, skip, limit):
        assert current_user.id == 2
        assert skip == 5
        assert limit == 10
        return [reservation]

    monkeypatch.setattr(
        reservations,
        "get_my_reservations_service",
        mock_get_my_reservations,
    )

    response = client.get(
        "/api/v1/reservations/me?skip=5&limit=10"
    )

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": 1,
            "user_id": 2,
            "room_id": 3,
            "start_time": "2026-12-15T10:00:00-03:00",
            "end_time": "2026-12-15T11:00:00-03:00",
            "status": "active",
        }
    ]


def test_get_my_reservations_without_token(monkeypatch):
    client = setup_client(monkeypatch)

    response = client.get("/api/v1/reservations/me")

    assert response.status_code == 401


@pytest.mark.parametrize(
    "params",
    [
        {"skip": -1},
        {"limit": 0},
        {"limit": 101},
    ],
)
def test_get_my_reservations_invalid_pagination(monkeypatch, params):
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

    response = client.get(
        "/api/v1/reservations/me",
        params=params,
    )

    assert response.status_code == 422


def test_get_all_reservations_admin_success(monkeypatch):
    client = setup_client(monkeypatch)

    admin = SimpleNamespace(
        id=1,
        name="Administrador",
        email="admin@example.com",
        role="admin",
        is_active=True,
    )

    reservation = SimpleNamespace(
        id=1,
        user_id=2,
        room_id=3,
        start_time="2026-12-15T10:00:00-03:00",
        end_time="2026-12-15T11:00:00-03:00",
        status="active",
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: admin,
    )

    def mock_get_all_reservations(
        db,
        current_user,
        room_id,
        user_id,
        start_date,
        end_date,
        skip,
        limit,
    ):
        assert current_user.id == 1
        assert room_id == 3
        assert user_id == 2
        assert start_date.isoformat() == "2026-12-15T00:00:00-03:00"
        assert end_date.isoformat() == "2026-12-16T00:00:00-03:00"
        assert skip == 5
        assert limit == 10

        return [reservation]

    monkeypatch.setattr(
        reservations,
        "get_all_reservations_service",
        mock_get_all_reservations,
    )

    response = client.get(
        "/api/v1/reservations"
        "?room_id=3"
        "&user_id=2"
        "&start_date=2026-12-15T00:00:00-03:00"
        "&end_date=2026-12-16T00:00:00-03:00"
        "&skip=5"
        "&limit=10"
    )

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": 1,
            "user_id": 2,
            "room_id": 3,
            "start_time": "2026-12-15T10:00:00-03:00",
            "end_time": "2026-12-15T11:00:00-03:00",
            "status": "active",
        }
    ]


def test_get_all_reservations_without_token(monkeypatch):
    client = setup_client(monkeypatch)

    response = client.get("/api/v1/reservations")

    assert response.status_code == 401


def test_get_all_reservations_forbidden_for_regular_user(monkeypatch):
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

    response = client.get("/api/v1/reservations")

    assert response.status_code == 403


@pytest.mark.parametrize(
    "params",
    [
        {"room_id": 0},
        {"user_id": 0},
        {"skip": -1},
        {"limit": 0},
        {"limit": 101},
    ],
)
def test_get_all_reservations_invalid_params(monkeypatch, params):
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
        get_current_user,
        lambda: admin,
    )

    response = client.get(
        "/api/v1/reservations",
        params=params,
    )

    assert response.status_code == 422


def test_cancel_reservation_success(monkeypatch):
    client = setup_client(monkeypatch)

    user = SimpleNamespace(
        id=2,
        name="Usuário",
        email="user@example.com",
        role="user",
        is_active=True,
    )

    reservation = SimpleNamespace(
        id=1,
        user_id=2,
        room_id=3,
        start_time="2026-12-15T10:00:00-03:00",
        end_time="2026-12-15T11:00:00-03:00",
        status="cancelled",
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: user,
    )

    def mock_cancel_reservation(db, current_user, reservation_id):
        assert current_user.id == 2
        assert reservation_id == 1
        return reservation

    monkeypatch.setattr(
        reservations,
        "cancel_reservation_service",
        mock_cancel_reservation,
    )

    response = client.patch(
        "/api/v1/reservations/1/cancel"
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "user_id": 2,
        "room_id": 3,
        "start_time": "2026-12-15T10:00:00-03:00",
        "end_time": "2026-12-15T11:00:00-03:00",
        "status": "cancelled",
    }


def test_admin_can_cancel_another_users_reservation(monkeypatch):
    client = setup_client(monkeypatch)

    admin = SimpleNamespace(
        id=1,
        name="Administrador",
        email="admin@example.com",
        role="admin",
        is_active=True,
    )

    reservation = SimpleNamespace(
        id=1,
        user_id=2,
        room_id=3,
        start_time="2026-12-15T10:00:00-03:00",
        end_time="2026-12-15T11:00:00-03:00",
        status="cancelled",
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: admin,
    )

    def mock_cancel_reservation(db, current_user, reservation_id):
        assert current_user.id == 1
        assert current_user.role == "admin"
        assert reservation_id == 1
        return reservation

    monkeypatch.setattr(
        reservations,
        "cancel_reservation_service",
        mock_cancel_reservation,
    )

    response = client.patch(
        "/api/v1/reservations/1/cancel"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["user_id"] == 2


def test_cancel_reservation_without_token(monkeypatch):
    client = setup_client(monkeypatch)

    response = client.patch(
        "/api/v1/reservations/1/cancel"
    )

    assert response.status_code == 401


def test_cancel_reservation_not_found(monkeypatch):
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

    def mock_cancel_reservation(db, current_user, reservation_id):
        raise reservations.ReservationNotFoundError(
            "Reserva não encontrada."
        )

    monkeypatch.setattr(
        reservations,
        "cancel_reservation_service",
        mock_cancel_reservation,
    )

    response = client.patch(
        "/api/v1/reservations/999/cancel"
    )

    assert response.status_code == 404


def test_cancel_reservation_forbidden_for_another_user(monkeypatch):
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

    def mock_cancel_reservation(db, current_user, reservation_id):
        raise reservations.ReservationPermissionError(
            "Você não tem permissão para cancelar esta reserva."
        )

    monkeypatch.setattr(
        reservations,
        "cancel_reservation_service",
        mock_cancel_reservation,
    )

    response = client.patch(
        "/api/v1/reservations/1/cancel"
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    "message",
    [
        "A reserva já foi cancelada.",
        "O cancelamento deve ocorrer com pelo menos uma hora de antecedência.",
    ],
)
def test_cancel_reservation_business_rule_error(monkeypatch, message):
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

    def mock_cancel_reservation(db, current_user, reservation_id):
        raise reservations.ReservationCancellationError(message)

    monkeypatch.setattr(
        reservations,
        "cancel_reservation_service",
        mock_cancel_reservation,
    )

    response = client.patch(
        "/api/v1/reservations/1/cancel"
    )

    assert response.status_code == 409


def test_cancel_reservation_invalid_id(monkeypatch):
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

    response = client.patch(
        "/api/v1/reservations/abc/cancel"
    )

    assert response.status_code == 422



def test_get_room_availability_success(monkeypatch):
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

    availability = SimpleNamespace(
        room_id=3,
        date="2030-01-15",
        available_intervals=[
            SimpleNamespace(
                start_time=time(7, 0),
                end_time=time(9, 0),
            ),
            SimpleNamespace(
                start_time=time(10, 0),
                end_time=time(20, 0),
            ),
        ],
    )

    def mock_get_room_availability(db, room_id, target_date):
        assert room_id == 3
        assert target_date.isoformat() == "2030-01-15"
        return availability

    monkeypatch.setattr(
        reservations,
        "get_room_availability_service",
        mock_get_room_availability,
    )

    response = client.get(
        "/api/v1/reservations/availability"
        "?room_id=3&date=2030-01-15"
    )

    assert response.status_code == 200
    assert response.json() == {
        "room_id": 3,
        "date": "2030-01-15",
        "available_intervals": [
            {
                "start_time": "07:00:00",
                "end_time": "09:00:00",
            },
            {
                "start_time": "10:00:00",
                "end_time": "20:00:00",
            },
        ],
    }


def test_get_room_availability_without_token(monkeypatch):
    client = setup_client(monkeypatch)

    response = client.get(
        "/api/v1/reservations/availability"
        "?room_id=3&date=2030-01-15"
    )

    assert response.status_code == 401


def test_get_room_availability_room_not_found(monkeypatch):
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

    def mock_get_room_availability(db, room_id, target_date):
        raise RoomNotFoundError("Sala não encontrada.")

    monkeypatch.setattr(
        reservations,
        "get_room_availability_service",
        mock_get_room_availability,
    )

    response = client.get(
        "/api/v1/reservations/availability"
        "?room_id=999999&date=2030-01-15"
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Sala não encontrada.",
    }


@pytest.mark.parametrize(
    "params",
    [
        {"date": "2030-01-15"},
        {"room_id": 3},
        {"room_id": 0, "date": "2030-01-15"},
        {"room_id": -1, "date": "2030-01-15"},
        {"room_id": 3, "date": "data-invalida"},
    ],
)
def test_get_room_availability_invalid_params(monkeypatch, params):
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

    response = client.get(
        "/api/v1/reservations/availability",
        params=params,
    )

    assert response.status_code == 422
