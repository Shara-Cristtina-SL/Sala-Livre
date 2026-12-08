
from unittest.mock import MagicMock

from app.models.room import Room
from app.repositories.room_repository import (
    get_room_by_id,
    get_rooms,
    create_room,
)


def test_get_room_by_id_returns_room():
    db = MagicMock()
    room = Room(
        id=1,
        name="Sala de Reunião",
        location="Bloco A",
        capacity=10,
        is_active=True,
    )

    db.get.return_value = room

    result = get_room_by_id(db, 1)

    assert result is room
    db.get.assert_called_once_with(Room, 1)


def test_get_room_by_id_returns_none_when_not_found():
    db = MagicMock()
    db.get.return_value = None

    result = get_room_by_id(db, 999)

    assert result is None
    db.get.assert_called_once_with(Room, 999)


def test_get_rooms_returns_rooms_with_pagination():
    db = MagicMock()

    rooms = [
        Room(
            id=1,
            name="Sala A",
            location="Bloco A",
            capacity=10,
            is_active=True,
        ),
        Room(
            id=2,
            name="Sala B",
            location="Bloco B",
            capacity=8,
            is_active=True,
        ),
    ]

    db.scalars.return_value.all.return_value = rooms

    result = get_rooms(db, skip=0, limit=2)

    assert result == rooms
    db.scalars.assert_called_once()


def test_create_room_adds_room_to_session():
    db = MagicMock()

    room = Room(
        name="Sala de Reunião",
        location="Bloco A",
        capacity=10,
        is_active=True,
    )

    result = create_room(db, room)

    assert result is room
    db.add.assert_called_once_with(room)
    db.commit.assert_not_called()
    db.refresh.assert_not_called()