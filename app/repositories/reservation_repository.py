from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.reservation import Reservation


def create_reservation(
    db: Session,
    reservation: Reservation,
) -> Reservation:
    db.add(reservation)
    return reservation


def get_reservation_by_id(
    db: Session,
    reservation_id: int,
) -> Reservation | None:
    return db.get(Reservation, reservation_id)


def get_reservations_by_user(
    db: Session,
    user_id: int,
    skip: int = 0,
    limit: int = 50,
) -> list[Reservation]:
    statement = (
        select(Reservation)
        .where(Reservation.user_id == user_id)
        .order_by(Reservation.start_time, Reservation.id)
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(statement).all())


def get_reservations(
    db: Session,
    room_id: int | None = None,
    user_id: int | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    skip: int = 0,
    limit: int = 50,
) -> list[Reservation]:
    statement = select(Reservation)

    if room_id is not None:
        statement = statement.where(Reservation.room_id == room_id)

    if user_id is not None:
        statement = statement.where(Reservation.user_id == user_id)

    if start_date is not None:
        statement = statement.where(Reservation.end_time > start_date)

    if end_date is not None:
        statement = statement.where(Reservation.start_time < end_date)

    statement = (
        statement
        .order_by(Reservation.start_time, Reservation.id)
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(statement).all())


def get_active_reservations_by_room(
    db: Session,
    room_id: int,
    start_time: datetime,
    end_time: datetime,
) -> list[Reservation]:
    statement = (
        select(Reservation)
        .where(
            Reservation.room_id == room_id,
            Reservation.status == "active",
            Reservation.start_time < end_time,
            Reservation.end_time > start_time,
        )
        .order_by(Reservation.start_time)
    )

    return list(db.scalars(statement).all())


def count_active_future_reservations(
    db: Session,
    user_id: int,
    current_time: datetime,
) -> int:
    statement = (
        select(func.count())
        .select_from(Reservation)
        .where(
            Reservation.user_id == user_id,
            Reservation.status == "active",
            Reservation.start_time > current_time,
        )
    )

    return db.scalar(statement) or 0
