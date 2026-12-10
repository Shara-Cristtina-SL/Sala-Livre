from unittest.mock import MagicMock, patch

import pytest

from app.models.room import Room
from app.schemas.room import RoomCreate, RoomUpdate, RoomStatusUpdate

from app.services.room_service import (
    create_room, 
    list_rooms,
    update_room,
    update_room_status,
    RoomNotFoundError,
)
def test_create_room_success():
    db = MagicMock()

    room_data = RoomCreate(
        name="Sala de Reunião",
        location="Bloco A",
        capacity=10,
    )

    result = create_room(db, room_data)

    assert isinstance(result, Room)
    assert result.name == "Sala de Reunião"
    assert result.location == "Bloco A"
    assert result.capacity == 10
    assert result.is_active is True

    db.add.assert_called_once_with(result)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(result)
    db.rollback.assert_not_called()


def test_create_room_rolls_back_on_error():
    db = MagicMock()
    db.commit.side_effect = Exception("Erro no banco")

    room_data = RoomCreate(
        name="Sala de Reunião",
        location="Bloco A",
        capacity=10,
    )

    with pytest.raises(Exception, match="Erro no banco"):
        create_room(db, room_data)

    db.add.assert_called_once()
    db.commit.assert_called_once()
    db.rollback.assert_called_once()
    db.refresh.assert_not_called()


@patch("app.services.room_service.get_rooms")
def test_list_rooms_uses_pagination(mock_get_rooms):
    db = MagicMock()
    rooms = [Room(id=1, name="Sala A", location="Bloco A", capacity=10)]

    mock_get_rooms.return_value = rooms

    result = list_rooms(db, skip=10, limit=20)

    assert result == rooms
    mock_get_rooms.assert_called_once_with(
        db,
        skip=10,
        limit=20,
        is_active=True,
    )


@patch("app.services.room_service.get_rooms")
def test_list_rooms_can_include_inactive_rooms(mock_get_rooms):
    db = MagicMock()
    mock_get_rooms.return_value = []

    result = list_rooms(db, is_active=None)

    assert result == []
    mock_get_rooms.assert_called_once_with(
        db,
        skip=0,
        limit=50,
        is_active=None,
    )


def test_update_room_success():
    db = MagicMock()

    room = Room(
        id=1,
        name="Sala Antiga",
        location="Bloco A",
        capacity=5,
        is_active=True,
    )

    db.get.return_value = room

    room_data = RoomUpdate(
        name="Sala Atualizada",
        location="Bloco B",
        capacity=15,
    )

    result = update_room(db, 1, room_data)

    assert result is room
    assert result.name == "Sala Atualizada"
    assert result.location == "Bloco B"
    assert result.capacity == 15

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(room)
    db.rollback.assert_not_called()


def test_update_room_not_found():
    db = MagicMock()
    db.get.return_value = None

    room_data = RoomUpdate(
        name="Sala Atualizada",
        location="Bloco B",
        capacity=15,
    )

    with pytest.raises(RoomNotFoundError):
        update_room(db, 999, room_data)

    db.commit.assert_not_called()


def test_update_room_rolls_back_on_error():
    db = MagicMock()
    db.commit.side_effect = Exception("Erro no banco")

    room = Room(
        id=1,
        name="Sala Antiga",
        location="Bloco A",
        capacity=5,
        is_active=True,
    )

    db.get.return_value = room

    room_data = RoomUpdate(
        name="Sala Atualizada",
        location="Bloco B",
        capacity=15,
    )

    with pytest.raises(Exception, match="Erro no banco"):
        update_room(db, 1, room_data)

    db.commit.assert_called_once()
    db.rollback.assert_called_once()
    db.refresh.assert_not_called()


def test_update_room_status_deactivates_room():
    db = MagicMock()

    room = Room(
        id=1,
        name="Sala A",
        location="Bloco A",
        capacity=10,
        is_active=True,
    )

    db.get.return_value = room

    status_data = RoomStatusUpdate(is_active=False)

    result = update_room_status(db, 1, status_data)

    assert result.is_active is False

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(room)
    db.rollback.assert_not_called()


def test_update_room_status_not_found():
    db = MagicMock()
    db.get.return_value = None

    status_data = RoomStatusUpdate(is_active=False)

    with pytest.raises(RoomNotFoundError):
        update_room_status(db, 999, status_data)

    db.commit.assert_not_called()