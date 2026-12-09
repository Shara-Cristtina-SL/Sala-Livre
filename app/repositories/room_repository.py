from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.room import Room


def get_room_by_id(db: Session, room_id: int) -> Room | None:
    return db.get(Room, room_id)


def get_rooms(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    is_active: bool | None = True,
) -> list[Room]:
    statement = select(Room)

    if is_active is not None:
        statement = statement.where(Room.is_active == is_active)

    statement = (
        statement
        .order_by(Room.id)
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(statement).all())


def create_room(db: Session, room: Room) -> Room:
    db.add(room)
    return room

def update_room(db: Session, room: Room) -> Room:
    db.add(room)
    return room