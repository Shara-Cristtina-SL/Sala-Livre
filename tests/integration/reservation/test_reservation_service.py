from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from app.models.room import Room
from app.models.user import User
from app.models.reservation import Reservation

from app.schemas.reservation import ReservationCreate
from app.repositories.reservation_repository import get_reservation_by_id

from app.services.reservation_service import (
    create_reservation,
    get_my_reservations,
    get_all_reservations,
    cancel_reservation,
    get_room_availability,
    RoomNotFoundError,
    InactiveRoomError,
    ReservationConflictError,
    ReservationValidationError,
    ReservationLimitExceededError,
    ReservationNotFoundError,
    ReservationPermissionError,
    ReservationCancellationError,
)

from app.services import reservation_service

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


def test_create_reservation_persists_in_database(db_session):
    user = create_test_user(db_session, "service1@example.com")
    room = create_test_room(db_session, "Sala de Integração")

    sao_paulo = ZoneInfo("America/Sao_Paulo")

    start = (
        datetime.now(sao_paulo)
        .replace(hour=10, minute=0, second=0, microsecond=0)
        + timedelta(days=1)
    )
    end = start + timedelta(hours=1)

    reservation_data = ReservationCreate(
        room_id=room.id,
        start_time=start,
        end_time=end,
    )

    result = create_reservation(
        db_session,
        user,
        reservation_data,
    )

    persisted = get_reservation_by_id(db_session, result.id)

    assert persisted is not None
    assert persisted.user_id == user.id
    assert persisted.room_id == room.id
    assert persisted.status == "active"
    assert persisted.start_time == start.astimezone(ZoneInfo("UTC"))
    assert persisted.end_time == end.astimezone(ZoneInfo("UTC"))


import pytest

from app.services.reservation_service import (
    ReservationValidationError,
)


def test_create_reservation_rejects_past_start_time(db_session):
    user = create_test_user(db_session, "service2@example.com")
    room = create_test_room(db_session, "Sala Passado")

    sao_paulo = ZoneInfo("America/Sao_Paulo")

    start = datetime.now(sao_paulo) - timedelta(hours=2)
    end = start + timedelta(hours=1)

    reservation_data = ReservationCreate(
        room_id=room.id,
        start_time=start,
        end_time=end,
    )

    with pytest.raises(
        ReservationValidationError,
        match="horário no passado",
    ):
        create_reservation(
            db_session,
            user,
            reservation_data,
        )



def create_existing_reservation(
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
    db_session.add(reservation)
    db_session.flush()
    return reservation


def get_future_start(hour=10):
    sao_paulo = ZoneInfo("America/Sao_Paulo")

    return (
        datetime.now(sao_paulo)
        + timedelta(days=1)
    ).replace(
        hour=hour,
        minute=0,
        second=0,
        microsecond=0,
    )


def test_create_reservation_rejects_nonexistent_room(db_session):
    user = create_test_user(db_session, "service3@example.com")

    start = get_future_start()

    reservation_data = ReservationCreate(
        room_id=999999,
        start_time=start,
        end_time=start + timedelta(hours=1),
    )

    with pytest.raises(RoomNotFoundError):
        create_reservation(db_session, user, reservation_data)


@pytest.mark.parametrize("duration_minutes", [29, 241])
def test_create_reservation_rejects_invalid_duration(
    db_session,
    duration_minutes,
):
    user = create_test_user(
        db_session,
        f"service_duration_{duration_minutes}@example.com",
    )
    room = create_test_room(db_session, "Sala Duração")

    start = get_future_start()

    reservation_data = ReservationCreate(
        room_id=room.id,
        start_time=start,
        end_time=start + timedelta(minutes=duration_minutes),
    )

    with pytest.raises(
        ReservationValidationError,
        match="duração da reserva",
    ):
        create_reservation(db_session, user, reservation_data)


@pytest.mark.parametrize(
    ("start_hour", "start_minute", "duration_minutes"),
    [
        (6, 59, 60),
        (19, 30, 60),
    ],
)
def test_create_reservation_rejects_outside_business_hours(
    db_session,
    start_hour,
    start_minute,
    duration_minutes,
):
    user = create_test_user(
        db_session,
        f"service_hours_{start_hour}_{start_minute}@example.com",
    )
    room = create_test_room(db_session, "Sala Expediente")

    start = get_future_start().replace(
        hour=start_hour,
        minute=start_minute,
    )

    reservation_data = ReservationCreate(
        room_id=room.id,
        start_time=start,
        end_time=start + timedelta(minutes=duration_minutes),
    )

    with pytest.raises(
        ReservationValidationError,
        match="entre 07:00 e 20:00",
    ):
        create_reservation(db_session, user, reservation_data)


def test_create_reservation_rejects_different_local_dates(db_session):
    user = create_test_user(db_session, "service_crossday@example.com")
    room = create_test_room(db_session, "Sala Virada")

    start = get_future_start().replace(hour=23, minute=30)
    end = start + timedelta(hours=1)

    reservation_data = ReservationCreate(
        room_id=room.id,
        start_time=start,
        end_time=end,
    )

    with pytest.raises(
        ReservationValidationError,
        match="mesmo dia",
    ):
        create_reservation(db_session, user, reservation_data)


def test_create_reservation_rejects_inactive_room(db_session):
    user = create_test_user(db_session, "service_inactive@example.com")
    room = create_test_room(db_session, "Sala Inativa")

    room.is_active = False
    db_session.flush()

    start = get_future_start()

    reservation_data = ReservationCreate(
        room_id=room.id,
        start_time=start,
        end_time=start + timedelta(hours=1),
    )

    with pytest.raises(InactiveRoomError):
        create_reservation(db_session, user, reservation_data)


def test_create_reservation_rejects_fourth_future_reservation(db_session):
    user = create_test_user(db_session, "service_limit@example.com")
    room = create_test_room(db_session, "Sala Limite")

    start = get_future_start()

    for index in range(3):
        reservation_start = start + timedelta(hours=index)

        create_existing_reservation(
            db_session,
            user.id,
            room.id,
            reservation_start,
            reservation_start + timedelta(hours=1),
        )

    new_start = start + timedelta(hours=3)

    reservation_data = ReservationCreate(
        room_id=room.id,
        start_time=new_start,
        end_time=new_start + timedelta(hours=1),
    )

    with pytest.raises(ReservationLimitExceededError):
        create_reservation(db_session, user, reservation_data)


def test_create_reservation_rejects_active_overlap(db_session):
    user = create_test_user(db_session, "service_conflict@example.com")
    room = create_test_room(db_session, "Sala Conflito")

    start = get_future_start()

    create_existing_reservation(
        db_session,
        user.id,
        room.id,
        start,
        start + timedelta(hours=1),
    )

    reservation_data = ReservationCreate(
        room_id=room.id,
        start_time=start + timedelta(minutes=30),
        end_time=start + timedelta(hours=1, minutes=30),
    )

    with pytest.raises(ReservationConflictError):
        create_reservation(db_session, user, reservation_data)


def test_create_reservation_allows_adjacent_reservations(db_session):
    user = create_test_user(db_session, "service_adjacent@example.com")
    room = create_test_room(db_session, "Sala Consecutiva")

    start = get_future_start()

    create_existing_reservation(
        db_session,
        user.id,
        room.id,
        start,
        start + timedelta(hours=1),
    )

    new_start = start + timedelta(hours=1)

    reservation_data = ReservationCreate(
        room_id=room.id,
        start_time=new_start,
        end_time=new_start + timedelta(hours=1),
    )

    result = create_reservation(
        db_session,
        user,
        reservation_data,
    )

    assert result.id is not None
    assert result.status == "active"
    assert result.start_time == new_start.astimezone(ZoneInfo("UTC"))


def test_database_constraint_rejects_overlap_even_without_precheck(
    db_session,
    monkeypatch,
):
    user = create_test_user(db_session, "service_constraint@example.com")
    room = create_test_room(db_session, "Sala Constraint")

    start = get_future_start()

    create_existing_reservation(
        db_session,
        user.id,
        room.id,
        start,
        start + timedelta(hours=1),
    )

    reservation_data = ReservationCreate(
        room_id=room.id,
        start_time=start + timedelta(minutes=30),
        end_time=start + timedelta(hours=1, minutes=30),
    )

    # Simula uma situação em que a consulta prévia não encontrou conflito.
    # A constraint do PostgreSQL continua protegendo a integridade.
    monkeypatch.setattr(
        "app.services.reservation_service.get_active_reservations_by_room",
        lambda *args: [],
    )

    with pytest.raises(ReservationConflictError):
        create_reservation(
            db_session,
            user,
            reservation_data,
        )



def test_get_my_reservations_returns_only_current_user_records(db_session):
    user1 = create_test_user(db_session, "list_user1@example.com")
    user2 = create_test_user(db_session, "list_user2@example.com")
    room = create_test_room(db_session, "Sala Listagem")

    start = get_future_start()

    own_reservation = create_existing_reservation(
        db_session,
        user1.id,
        room.id,
        start,
        start + timedelta(hours=1),
    )

    create_existing_reservation(
        db_session,
        user2.id,
        room.id,
        start + timedelta(hours=2),
        start + timedelta(hours=3),
    )

    result = get_my_reservations(db_session, user1)

    assert len(result) == 1
    assert result[0].id == own_reservation.id
    assert result[0].user_id == user1.id


def test_get_all_reservations_admin_with_filters(db_session):
    admin = create_test_user(db_session, "list_admin@example.com")
    admin.role = "admin"

    user = create_test_user(db_session, "list_target@example.com")
    room1 = create_test_room(db_session, "Sala Filtro 1")
    room2 = create_test_room(db_session, "Sala Filtro 2")

    start = get_future_start()

    expected = create_existing_reservation(
        db_session,
        user.id,
        room1.id,
        start,
        start + timedelta(hours=1),
    )

    create_existing_reservation(
        db_session,
        user.id,
        room2.id,
        start + timedelta(hours=2),
        start + timedelta(hours=3),
    )

    db_session.flush()

    result = get_all_reservations(
        db_session,
        admin,
        room_id=room1.id,
        user_id=user.id,
    )

    assert len(result) == 1
    assert result[0].id == expected.id


def test_get_all_reservations_rejects_regular_user(db_session):
    user = create_test_user(db_session, "list_forbidden@example.com")

    with pytest.raises(ReservationPermissionError):
        get_all_reservations(db_session, user)


def test_cancel_reservation_persists_cancelled_status(db_session):
    user = create_test_user(db_session, "cancel_owner@example.com")
    room = create_test_room(db_session, "Sala Cancelamento")

    start = get_future_start()

    reservation = create_existing_reservation(
        db_session,
        user.id,
        room.id,
        start,
        start + timedelta(hours=1),
    )

    result = cancel_reservation(
        db_session,
        user,
        reservation.id,
    )

    db_session.expire_all()

    persisted = get_reservation_by_id(db_session, reservation.id)

    assert result.status == "cancelled"
    assert persisted.status == "cancelled"


def test_admin_can_cancel_another_users_reservation(db_session):
    admin = create_test_user(db_session, "cancel_admin@example.com")
    admin.role = "admin"

    owner = create_test_user(db_session, "cancel_other_owner@example.com")
    room = create_test_room(db_session, "Sala Cancelamento Admin")

    start = get_future_start()

    reservation = create_existing_reservation(
        db_session,
        owner.id,
        room.id,
        start,
        start + timedelta(hours=1),
    )

    result = cancel_reservation(
        db_session,
        admin,
        reservation.id,
    )

    assert result.status == "cancelled"


def test_cancel_reservation_rejects_non_owner(db_session):
    owner = create_test_user(db_session, "cancel_real_owner@example.com")
    other_user = create_test_user(db_session, "cancel_other_user@example.com")
    room = create_test_room(db_session, "Sala Proteção")

    start = get_future_start()

    reservation = create_existing_reservation(
        db_session,
        owner.id,
        room.id,
        start,
        start + timedelta(hours=1),
    )

    with pytest.raises(ReservationPermissionError):
        cancel_reservation(
            db_session,
            other_user,
            reservation.id,
        )

    db_session.refresh(reservation)
    assert reservation.status == "active"


def test_cancel_reservation_rejects_nonexistent_id(db_session):
    user = create_test_user(db_session, "cancel_missing@example.com")

    with pytest.raises(ReservationNotFoundError):
        cancel_reservation(
            db_session,
            user,
            999999,
        )


def test_cancel_reservation_rejects_already_cancelled(db_session):
    user = create_test_user(db_session, "cancel_twice@example.com")
    room = create_test_room(db_session, "Sala Cancelada")

    start = get_future_start()

    reservation = create_existing_reservation(
        db_session,
        user.id,
        room.id,
        start,
        start + timedelta(hours=1),
        status="cancelled",
    )

    with pytest.raises(ReservationCancellationError):
        cancel_reservation(
            db_session,
            user,
            reservation.id,
        )


def test_cancel_reservation_rejects_less_than_one_hour_before(db_session):
    user = create_test_user(db_session, "cancel_late@example.com")
    room = create_test_room(db_session, "Sala Cancelamento Tardio")

    start = datetime.now(timezone.utc) + timedelta(minutes=59)

    reservation = create_existing_reservation(
        db_session,
        user.id,
        room.id,
        start,
        start + timedelta(hours=1),
    )

    with pytest.raises(
        ReservationCancellationError,
        match="pelo menos uma hora",
    ):
        cancel_reservation(
            db_session,
            user,
            reservation.id,
        )

    db_session.refresh(reservation)
    assert reservation.status == "active"


def test_cancel_reservation_exactly_one_hour_before_is_allowed(
    db_session,
    monkeypatch,
):
    user = create_test_user(db_session, "cancel_exact_hour@example.com")
    room = create_test_room(db_session, "Sala Limite Uma Hora")

    fixed_now = datetime(
        2030, 1, 15, 12, 0, tzinfo=timezone.utc
    )

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            if tz is not None:
                return fixed_now.astimezone(tz)
            return fixed_now.replace(tzinfo=None)

    monkeypatch.setattr(
        reservation_service,
        "datetime",
        FixedDateTime,
    )

    reservation = create_existing_reservation(
        db_session,
        user.id,
        room.id,
        fixed_now + timedelta(hours=1),
        fixed_now + timedelta(hours=2),
    )

    result = cancel_reservation(
        db_session,
        user,
        reservation.id,
    )

    assert result.status == "cancelled"



def test_get_room_availability_without_reservations(db_session):
    room = create_test_room(
        db_session,
        "Sala Disponibilidade Livre",
    )

    target_date = date(2030, 1, 15)

    result = get_room_availability(
        db_session,
        room.id,
        target_date,
    )

    assert result.room_id == room.id
    assert result.date == target_date

    assert [
        (interval.start_time, interval.end_time)
        for interval in result.available_intervals
    ] == [
        (time(7, 0), time(20, 0)),
    ]


def test_get_room_availability_excludes_active_reservations(
    db_session,
):
    user = create_test_user(
        db_session,
        "availability_active@example.com",
    )
    room = create_test_room(
        db_session,
        "Sala Reservas Ativas",
    )

    target_date = date(2030, 1, 15)

    # Horários armazenados em UTC:
    # 12h–13h UTC = 09h–10h em São Paulo.
    create_existing_reservation(
        db_session,
        user.id,
        room.id,
        datetime(2030, 1, 15, 12, 0, tzinfo=timezone.utc),
        datetime(2030, 1, 15, 13, 0, tzinfo=timezone.utc),
    )

    # 16h–17h UTC = 13h–14h em São Paulo.
    create_existing_reservation(
        db_session,
        user.id,
        room.id,
        datetime(2030, 1, 15, 16, 0, tzinfo=timezone.utc),
        datetime(2030, 1, 15, 17, 0, tzinfo=timezone.utc),
    )

    result = get_room_availability(
        db_session,
        room.id,
        target_date,
    )

    assert [
        (interval.start_time, interval.end_time)
        for interval in result.available_intervals
    ] == [
        (time(7, 0), time(9, 0)),
        (time(10, 0), time(13, 0)),
        (time(14, 0), time(20, 0)),
    ]


def test_get_room_availability_ignores_cancelled_reservations(
    db_session,
):
    user = create_test_user(
        db_session,
        "availability_cancelled@example.com",
    )
    room = create_test_room(
        db_session,
        "Sala Reserva Cancelada",
    )

    target_date = date(2030, 1, 15)

    create_existing_reservation(
        db_session,
        user.id,
        room.id,
        datetime(2030, 1, 15, 12, 0, tzinfo=timezone.utc),
        datetime(2030, 1, 15, 13, 0, tzinfo=timezone.utc),
        status="cancelled",
    )

    result = get_room_availability(
        db_session,
        room.id,
        target_date,
    )

    assert [
        (interval.start_time, interval.end_time)
        for interval in result.available_intervals
    ] == [
        (time(7, 0), time(20, 0)),
    ]


def test_get_room_availability_rejects_nonexistent_room(
    db_session,
):
    with pytest.raises(RoomNotFoundError):
        get_room_availability(
            db_session,
            999999,
            date(2030, 1, 15),
        )
