from app.models.room import Room
from app.repositories.room_repository import (
    get_room_by_id,
    get_rooms,
    create_room,
    update_room,
)


def test_get_room_by_id_returns_room(db_session):
    room = Room(
        name="Sala de Reunião",
        location="Bloco A",
        capacity=10,
        is_active=True,
    )

    create_room(db_session, room)
    db_session.flush()

    result = get_room_by_id(db_session, room.id)

    assert result is not None
    assert result.id == room.id
    assert result.name == "Sala de Reunião"


def test_get_room_by_id_returns_none_when_not_found(db_session):
    result = get_room_by_id(db_session, 999999)

    assert result is None


def test_get_rooms_returns_rooms_with_pagination(db_session):
    rooms = [
        Room(
            name="Sala A",
            location="Bloco A",
            capacity=10,
            is_active=True,
        ),
        Room(
            name="Sala B",
            location="Bloco B",
            capacity=8,
            is_active=True,
        ),
        Room(
            name="Sala C",
            location="Bloco C",
            capacity=12,
            is_active=True,
        ),
    ]

    for room in rooms:
        create_room(db_session, room)

    db_session.flush()

    result = get_rooms(db_session, skip=1, limit=1)

    assert len(result) == 1
    assert result[0].name == "Sala B"


def test_get_rooms_filters_by_active_status(db_session):
    rooms = [
        Room(
            name="Sala Ativa",
            location="Bloco A",
            capacity=10,
            is_active=True,
        ),
        Room(
            name="Sala Inativa",
            location="Bloco B",
            capacity=8,
            is_active=False,
        ),
    ]

    for room in rooms:
        create_room(db_session, room)

    db_session.flush()

    active_rooms = get_rooms(db_session, is_active=True)
    inactive_rooms = get_rooms(db_session, is_active=False)

    assert len(active_rooms) == 1
    assert active_rooms[0].name == "Sala Ativa"

    assert len(inactive_rooms) == 1
    assert inactive_rooms[0].name == "Sala Inativa"


def test_get_rooms_returns_all_when_active_filter_is_none(db_session):
    rooms = [
        Room(
            name="Sala Ativa",
            location="Bloco A",
            capacity=10,
            is_active=True,
        ),
        Room(
            name="Sala Inativa",
            location="Bloco B",
            capacity=8,
            is_active=False,
        ),
    ]

    for room in rooms:
        create_room(db_session, room)

    db_session.flush()

    result = get_rooms(db_session, is_active=None)

    assert len(result) == 2


def test_create_room_persists_room_in_database(db_session):
    room = Room(
        name="Sala de Reunião",
        location="Bloco A",
        capacity=10,
        is_active=True,
    )

    result = create_room(db_session, room)
    db_session.flush()

    assert result.id is not None

    persisted_room = get_room_by_id(db_session, result.id)

    assert persisted_room is not None
    assert persisted_room.name == room.name
    assert persisted_room.location == room.location
    assert persisted_room.capacity == room.capacity
    assert persisted_room.is_active is True


def test_update_room_persists_changes(db_session):
    room = Room(
        name="Sala Original",
        location="Bloco A",
        capacity=10,
        is_active=True,
    )

    create_room(db_session, room)
    db_session.flush()

    room.name = "Sala Atualizada"
    room.capacity = 20

    result = update_room(db_session, room)
    db_session.flush()

    persisted_room = get_room_by_id(db_session, room.id)

    assert result.id == room.id
    assert persisted_room is not None
    assert persisted_room.name == "Sala Atualizada"
    assert persisted_room.capacity == 20
