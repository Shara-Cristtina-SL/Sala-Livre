import pytest

from sqlalchemy import select, func, text
from sqlalchemy.exc import IntegrityError

from app.models.room import Room
from app.schemas.room import RoomCreate, RoomUpdate, RoomStatusUpdate

from app.services.room_service import (
    create_room,
    list_rooms,
    update_room,
    update_room_status,
    RoomNotFoundError,
)


def test_create_room_success(db_session):
    room_data = RoomCreate(
        name="Sala de Reunião",
        location="Bloco A",
        capacity=10,
    )

    result = create_room(db_session, room_data)

    assert isinstance(result, Room)
    assert result.id is not None
    assert result.name == "Sala de Reunião"
    assert result.location == "Bloco A"
    assert result.capacity == 10
    assert result.is_active is True

    persisted_room = db_session.get(Room, result.id)

    assert persisted_room is not None
    assert persisted_room.name == "Sala de Reunião"


def test_create_room_rolls_back_on_database_error(db_session):
    room_data = RoomCreate(
        name="Sala Inválida",
        location="Bloco A",
        capacity=10,
    )

    # Provoca uma violação real da constraint do banco.
    db_session.execute(
        text("""
            ALTER TABLE rooms
            ADD CONSTRAINT test_room_name_unique
            UNIQUE (name)
        """)
    )
    db_session.execute(
        text("""
            INSERT INTO rooms (name, location, capacity, is_active)
            VALUES ('Sala Inválida', 'Bloco A', 10, TRUE)
        """)
    )

    db_session.flush()
    db_session.commit()

    with pytest.raises(IntegrityError):
        create_room(db_session, room_data)

    # O serviço executou rollback após a falha.
    # A consulta deve continuar funcionando.
    remaining = db_session.execute(
        select(func.count()).select_from(Room)
    ).scalar_one()

    assert remaining == 1


def test_list_rooms_uses_pagination(db_session):
    rooms = [
        Room(name="Sala A", location="Bloco A", capacity=10),
        Room(name="Sala B", location="Bloco B", capacity=10),
        Room(name="Sala C", location="Bloco C", capacity=10),
    ]

    db_session.add_all(rooms)
    db_session.flush()

    result = list_rooms(db_session, skip=1, limit=1)

    assert len(result) == 1
    assert result[0].name == "Sala B"


def test_list_rooms_can_include_inactive_rooms(db_session):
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
            capacity=10,
            is_active=False,
        ),
    ]

    db_session.add_all(rooms)
    db_session.flush()

    result = list_rooms(db_session, is_active=None)

    assert len(result) == 2


def test_update_room_success(db_session):
    room = Room(
        name="Sala Antiga",
        location="Bloco A",
        capacity=5,
        is_active=True,
    )

    db_session.add(room)
    db_session.flush()

    room_data = RoomUpdate(
        name="Sala Atualizada",
        location="Bloco B",
        capacity=15,
    )

    result = update_room(db_session, room.id, room_data)

    assert result.name == "Sala Atualizada"
    assert result.location == "Bloco B"
    assert result.capacity == 15

    db_session.expire_all()
    persisted_room = db_session.get(Room, room.id)

    assert persisted_room.name == "Sala Atualizada"
    assert persisted_room.capacity == 15


def test_update_room_not_found(db_session):
    room_data = RoomUpdate(
        name="Sala Atualizada",
        location="Bloco B",
        capacity=15,
    )

    with pytest.raises(RoomNotFoundError):
        update_room(db_session, 999999, room_data)



def test_update_room_rolls_back_on_database_error(db_session):
    room = Room(
        name="Sala Original",
        location="Bloco A",
        capacity=5,
        is_active=True,
    )

    db_session.add(room)
    db_session.flush()

    db_session.execute(
        text("""
            ALTER TABLE rooms
            ADD CONSTRAINT test_room_name_unique
            UNIQUE (name)
        """)
    )

    db_session.execute(
        text("""
            INSERT INTO rooms (name, location, capacity, is_active)
            VALUES ('Sala Conflito', 'Bloco B', 10, TRUE)
        """)
    )

    db_session.flush()
    db_session.commit()

    room_id = room.id

    room_data = RoomUpdate(
        name="Sala Conflito",
        location="Bloco C",
        capacity=15,
    )

    with pytest.raises(IntegrityError):
        update_room(db_session, room_id, room_data)

    remaining = db_session.get(Room, room_id)

    assert remaining is not None
    assert remaining.name == "Sala Original"
    assert remaining.capacity == 5


def test_update_room_status_deactivates_room(db_session):
    room = Room(
        name="Sala A",
        location="Bloco A",
        capacity=10,
        is_active=True,
    )

    db_session.add(room)
    db_session.flush()

    result = update_room_status(
        db_session,
        room.id,
        RoomStatusUpdate(is_active=False),
    )

    assert result.is_active is False

    db_session.expire_all()
    persisted_room = db_session.get(Room, room.id)

    assert persisted_room.is_active is False


def test_update_room_status_not_found(db_session):
    with pytest.raises(RoomNotFoundError):
        update_room_status(
            db_session,
            999999,
            RoomStatusUpdate(is_active=False),
        )
