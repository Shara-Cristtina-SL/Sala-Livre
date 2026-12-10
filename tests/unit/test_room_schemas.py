
import pytest
from pydantic import ValidationError

from app.schemas.room import (
    RoomCreate,
    RoomUpdate,
    RoomStatusUpdate,
    RoomResponse,
)


def test_room_create():
    room = RoomCreate(
        name="Sala de Reunião A",
        location="3º andar",
        capacity=10,
    )

    assert room.name == "Sala de Reunião A"
    assert room.location == "3º andar"
    assert room.capacity == 10
    assert not hasattr(room, "is_active")


def test_room_create_removes_whitespace():
    room = RoomCreate(
        name="  Sala A  ",
        location="  3º andar  ",
        capacity=10,
    )

    assert room.name == "Sala A"
    assert room.location == "3º andar"


@pytest.mark.parametrize("field", ["name", "location"])
def test_room_create_rejects_empty_text_fields(field):
    data = {
        "name": "Sala A",
        "location": "3º andar",
        "capacity": 10,
    }
    data[field] = "   "

    with pytest.raises(ValidationError):
        RoomCreate(**data)


@pytest.mark.parametrize("capacity", [0, -1])
def test_room_create_rejects_invalid_capacity(capacity):
    with pytest.raises(ValidationError):
        RoomCreate(
            name="Sala A",
            location="3º andar",
            capacity=capacity,
        )


def test_room_update():
    room = RoomUpdate(
        name="Sala B",
        location="2º andar",
        capacity=15,
    )

    assert room.name == "Sala B"
    assert room.location == "2º andar"
    assert room.capacity == 15


def test_room_status_update():
    status = RoomStatusUpdate(is_active=False)

    assert status.is_active is False


def test_room_response():
    room = RoomResponse(
        id=1,
        name="Sala A",
        location="3º andar",
        capacity=10,
        is_active=True,
    )

    assert room.id == 1
    assert room.name == "Sala A"
    assert room.is_active is True
