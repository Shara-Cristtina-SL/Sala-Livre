from datetime import datetime, timedelta, timezone

from app.models.reservation import Reservation
from app.models.room import Room
from app.models.user import User
from app.repositories.reservation_repository import (
    create_reservation,
    get_reservation_by_id,
    get_reservations_by_user,
    get_reservations,
    get_active_reservations_by_room,
    count_active_future_reservations,
)


def create_test_user(db_session, email):
    user = User(
        name="Usuário Teste",
        email=email,
        password_hash="hash_teste",
        role="user",
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


def create_test_room(db_session, name):
    room = Room(
        name=name,
        location="Bloco A",
        capacity=10,
        is_active=True,
    )
    db_session.add(room)
    db_session.flush()
    return room


def create_test_reservation(
    db_session,
    user_id,
    room_id,
    start_time,
    end_time,
    status="active",
):
    reservation = Reservation(
        user_id=user_id,
        room_id=room_id,
        start_time=start_time,
        end_time=end_time,
        status=status,
    )
    create_reservation(db_session, reservation)
    db_session.flush()
    return reservation


def test_create_reservation_persists_in_database(db_session):
    user = create_test_user(db_session, "res1@example.com")
    room = create_test_room(db_session, "Sala A")

    start = datetime.now(timezone.utc) + timedelta(days=1)
    end = start + timedelta(hours=1)

    reservation = Reservation(
        user_id=user.id,
        room_id=room.id,
        start_time=start,
        end_time=end,
        status="active",
    )

    result = create_reservation(db_session, reservation)
    db_session.flush()

    persisted = get_reservation_by_id(db_session, result.id)

    assert persisted is not None
    assert persisted.user_id == user.id
    assert persisted.room_id == room.id
    assert persisted.status == "active"


def test_get_reservation_by_id_returns_reservation(db_session):
    user = create_test_user(db_session, "res2@example.com")
    room = create_test_room(db_session, "Sala B")

    start = datetime.now(timezone.utc) + timedelta(days=2)

    reservation = create_test_reservation(
        db_session,
        user.id,
        room.id,
        start,
        start + timedelta(hours=1),
    )

    result = get_reservation_by_id(db_session, reservation.id)

    assert result is not None
    assert result.id == reservation.id


def test_get_reservation_by_id_returns_none_when_not_found(db_session):
    result = get_reservation_by_id(db_session, 999999)

    assert result is None


def test_get_reservations_by_user_filters_and_paginates(db_session):
    user1 = create_test_user(db_session, "res3@example.com")
    user2 = create_test_user(db_session, "res4@example.com")
    room = create_test_room(db_session, "Sala C")

    base = datetime.now(timezone.utc) + timedelta(days=3)

    create_test_reservation(
        db_session, user1.id, room.id,
        base, base + timedelta(hours=1),
    )
    create_test_reservation(
        db_session, user1.id, room.id,
        base + timedelta(hours=2), base + timedelta(hours=3),
    )
    create_test_reservation(
        db_session, user2.id, room.id,
        base + timedelta(hours=4), base + timedelta(hours=5),
    )

    result = get_reservations_by_user(
        db_session,
        user1.id,
        skip=1,
        limit=1,
    )

    assert len(result) == 1
    assert result[0].user_id == user1.id
    assert result[0].start_time == base + timedelta(hours=2)


def test_get_reservations_filters_by_room_and_user(db_session):
    user1 = create_test_user(db_session, "res5@example.com")
    user2 = create_test_user(db_session, "res6@example.com")
    room1 = create_test_room(db_session, "Sala D")
    room2 = create_test_room(db_session, "Sala E")

    base = datetime.now(timezone.utc) + timedelta(days=4)

    create_test_reservation(
        db_session, user1.id, room1.id,
        base, base + timedelta(hours=1),
    )
    create_test_reservation(
        db_session, user2.id, room1.id,
        base + timedelta(hours=2), base + timedelta(hours=3),
    )
    create_test_reservation(
        db_session, user1.id, room2.id,
        base + timedelta(hours=4), base + timedelta(hours=5),
    )

    result = get_reservations(
        db_session,
        room_id=room1.id,
        user_id=user1.id,
    )

    assert len(result) == 1
    assert result[0].room_id == room1.id
    assert result[0].user_id == user1.id


def test_get_reservations_filters_by_date_intersection(db_session):
    user = create_test_user(db_session, "res7@example.com")
    room = create_test_room(db_session, "Sala F")

    base = datetime.now(timezone.utc) + timedelta(days=5)

    create_test_reservation(
        db_session, user.id, room.id,
        base, base + timedelta(hours=2),
    )
    create_test_reservation(
        db_session, user.id, room.id,
        base + timedelta(hours=3), base + timedelta(hours=5),
    )

    result = get_reservations(
        db_session,
        start_date=base + timedelta(hours=1),
        end_date=base + timedelta(hours=4),
    )

    assert len(result) == 2


def test_get_reservations_applies_pagination(db_session):
    user = create_test_user(db_session, "res8@example.com")
    room = create_test_room(db_session, "Sala G")

    base = datetime.now(timezone.utc) + timedelta(days=6)

    for index in range(3):
        start = base + timedelta(hours=index * 2)
        create_test_reservation(
            db_session,
            user.id,
            room.id,
            start,
            start + timedelta(hours=1),
        )

    result = get_reservations(
        db_session,
        skip=1,
        limit=1,
    )

    assert len(result) == 1
    assert result[0].start_time == base + timedelta(hours=2)


def test_get_active_reservations_by_room_returns_only_overlapping_active(
    db_session,
):
    user = create_test_user(db_session, "res9@example.com")
    room = create_test_room(db_session, "Sala H")

    base = datetime.now(timezone.utc) + timedelta(days=7)

    create_test_reservation(
        db_session, user.id, room.id,
        base, base + timedelta(hours=2),
        status="active",
    )
    create_test_reservation(
        db_session, user.id, room.id,
        base + timedelta(hours=3), base + timedelta(hours=4),
        status="active",
    )
    create_test_reservation(
        db_session, user.id, room.id,
        base + timedelta(hours=1), base + timedelta(hours=2),
        status="cancelled",
    )

    result = get_active_reservations_by_room(
        db_session,
        room.id,
        base + timedelta(minutes=30),
        base + timedelta(hours=1),
    )

    assert len(result) == 1
    assert result[0].status == "active"


def test_count_active_future_reservations(db_session):
    user = create_test_user(db_session, "res10@example.com")
    room = create_test_room(db_session, "Sala I")

    now = datetime.now(timezone.utc)

    create_test_reservation(
        db_session, user.id, room.id,
        now + timedelta(days=1),
        now + timedelta(days=1, hours=1),
        status="active",
    )
    create_test_reservation(
        db_session, user.id, room.id,
        now + timedelta(days=2),
        now + timedelta(days=2, hours=1),
        status="active",
    )
    create_test_reservation(
        db_session, user.id, room.id,
        now + timedelta(days=3),
        now + timedelta(days=3, hours=1),
        status="cancelled",
    )

    result = count_active_future_reservations(
        db_session,
        user.id,
        now,
    )

    assert result == 2
