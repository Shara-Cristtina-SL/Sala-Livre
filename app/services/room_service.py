from sqlalchemy.orm import Session

from app.models.room import Room
from app.schemas.room import (
    RoomCreate,
    RoomUpdate,
    RoomStatusUpdate,
)
from app.repositories.room_repository import (
    create_room as create_room_repository,
    get_rooms,
    get_room_by_id,
    update_room as update_room_repository,
)


class RoomNotFoundError(Exception):
    """Indica que a sala solicitada não existe."""


def create_room(db: Session, room_data: RoomCreate) -> Room:
    room = Room(
        **room_data.model_dump(),
        is_active=True,
    )

    create_room_repository(db, room)

    try:
        db.commit()
        db.refresh(room)
    except Exception:
        db.rollback()
        raise

    return room


def list_rooms(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    is_active: bool | None = True,
) -> list[Room]:
    return get_rooms(
        db,
        skip=skip,
        limit=limit,
        is_active=is_active,
    )

def update_room(
    db: Session,
    room_id: int,
    room_data: RoomUpdate,
) -> Room:
    room = get_room_by_id(db, room_id)

    if room is None:
        raise RoomNotFoundError("Sala não encontrada.")

    for field, value in room_data.model_dump().items():
        setattr(room, field, value)

    try:
        update_room_repository(db, room)
        db.commit()
        db.refresh(room)
    except Exception:
        db.rollback()
        raise

    return room


def update_room_status(
    db: Session,
    room_id: int,
    status_data: RoomStatusUpdate,
) -> Room:
    room = get_room_by_id(db, room_id)

    if room is None:
        raise RoomNotFoundError("Sala não encontrada.")

    room.is_active = status_data.is_active

    try:
        update_room_repository(db, room)
        db.commit()
        db.refresh(room)
    except Exception:
        db.rollback()
        raise

    return room
