
from datetime import date, datetime, time, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError
from zoneinfo import ZoneInfo

from app.models.reservation import Reservation
from app.models.room import Room
from app.models.user import User
from app.schemas.reservation import ReservationCreate

from app.services import reservation_service


SAO_PAULO = ZoneInfo("America/Sao_Paulo")


def create_test_data(
    start_time=None,
    duration_minutes=60,
    room_id=1,
):
    if start_time is None:
        start_time = (
            datetime.now(SAO_PAULO) + timedelta(days=2)
        ).replace(
            hour=10,
            minute=0,
            second=0,
            microsecond=0,
        )

    end_time = start_time + timedelta(minutes=duration_minutes)

    reservation_data = ReservationCreate(
        room_id=room_id,
        start_time=start_time,
        end_time=end_time,
    )

    user = User(id=1)

    room = Room(
        id=room_id,
        name="Sala de Reunião",
        location="Bloco A",
        capacity=10,
        is_active=True,
    )

    return reservation_data, user, room


def configure_dependencies(monkeypatch, room):
    db = MagicMock()

    mock_get_room = MagicMock(return_value=room)
    mock_count_reservations = MagicMock(return_value=0)
    mock_get_conflicts = MagicMock(return_value=[])
    mock_create_reservation = MagicMock()

    monkeypatch.setattr(
        reservation_service,
        "get_room_by_id",
        mock_get_room,
    )

    monkeypatch.setattr(
        reservation_service,
        "count_active_future_reservations",
        mock_count_reservations,
    )

    monkeypatch.setattr(
        reservation_service,
        "get_active_reservations_by_room",
        mock_get_conflicts,
    )

    monkeypatch.setattr(
        reservation_service,
        "create_reservation_repository",
        mock_create_reservation,
    )

    return (
        db,
        mock_get_room,
        mock_count_reservations,
        mock_get_conflicts,
        mock_create_reservation,
    )


def test_create_reservation_success(monkeypatch):
    reservation_data, user, room = create_test_data()

    (
        db,
        mock_get_room,
        mock_count,
        mock_conflicts,
        mock_create,
    ) = configure_dependencies(monkeypatch, room)

    result = reservation_service.create_reservation(
        db,
        user,
        reservation_data,
    )

    assert isinstance(result, Reservation)
    assert result.user_id == user.id
    assert result.room_id == room.id
    assert result.status == "active"

    mock_get_room.assert_called_once_with(db, room.id)
    mock_count.assert_called_once()
    mock_conflicts.assert_called_once()
    mock_create.assert_called_once_with(db, result)

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(result)
    db.rollback.assert_not_called()


def test_create_reservation_room_not_found(monkeypatch):
    reservation_data, user, _ = create_test_data()

    configure_dependencies(monkeypatch, None)

    with pytest.raises(reservation_service.RoomNotFoundError):
        reservation_service.create_reservation(
            MagicMock(),
            user,
            reservation_data,
        )


def test_create_reservation_inactive_room(monkeypatch):
    reservation_data, user, room = create_test_data()
    room.is_active = False

    db, _, mock_count, mock_conflicts, mock_create = (
        configure_dependencies(monkeypatch, room)
    )

    with pytest.raises(reservation_service.InactiveRoomError):
        reservation_service.create_reservation(
            db,
            user,
            reservation_data,
        )

    mock_count.assert_not_called()
    mock_conflicts.assert_not_called()
    mock_create.assert_not_called()
    db.commit.assert_not_called()


def test_create_reservation_rejects_past_time(monkeypatch):
    start_time = datetime.now(SAO_PAULO) - timedelta(days=1)

    reservation_data, user, room = create_test_data(
        start_time=start_time,
    )

    db, _, mock_count, mock_conflicts, mock_create = (
        configure_dependencies(monkeypatch, room)
    )

    with pytest.raises(reservation_service.ReservationValidationError):
        reservation_service.create_reservation(
            db,
            user,
            reservation_data,
        )

    mock_count.assert_not_called()
    mock_conflicts.assert_not_called()
    mock_create.assert_not_called()
    db.commit.assert_not_called()


@pytest.mark.parametrize(
    "duration",
    [29, 241],
)
def test_create_reservation_rejects_invalid_duration(
    monkeypatch,
    duration,
):
    reservation_data, user, room = create_test_data(
        duration_minutes=duration,
    )

    db, _, mock_count, mock_conflicts, mock_create = (
        configure_dependencies(monkeypatch, room)
    )

    with pytest.raises(reservation_service.ReservationValidationError):
        reservation_service.create_reservation(
            db,
            user,
            reservation_data,
        )

    mock_count.assert_not_called()
    mock_conflicts.assert_not_called()
    mock_create.assert_not_called()


@pytest.mark.parametrize(
    "start_hour,duration",
    [
        (6, 60),
        (19, 90),
    ],
)
def test_create_reservation_rejects_outside_business_hours(
    monkeypatch,
    start_hour,
    duration,
):
    start_time = (
        datetime.now(SAO_PAULO) + timedelta(days=2)
    ).replace(
        hour=start_hour,
        minute=0,
        second=0,
        microsecond=0,
    )

    reservation_data, user, room = create_test_data(
        start_time=start_time,
        duration_minutes=duration,
    )

    db, _, mock_count, mock_conflicts, mock_create = (
        configure_dependencies(monkeypatch, room)
    )

    with pytest.raises(reservation_service.ReservationValidationError):
        reservation_service.create_reservation(
            db,
            user,
            reservation_data,
        )

    mock_count.assert_not_called()
    mock_conflicts.assert_not_called()
    mock_create.assert_not_called()


def test_create_reservation_rejects_different_local_days(monkeypatch):
    start_time = (
        datetime.now(SAO_PAULO) + timedelta(days=2)
    ).replace(
        hour=19,
        minute=30,
        second=0,
        microsecond=0,
    )

    reservation_data, user, room = create_test_data(
        start_time=start_time,
        duration_minutes=60,
    )

    db, _, mock_count, mock_conflicts, mock_create = (
        configure_dependencies(monkeypatch, room)
    )

    with pytest.raises(reservation_service.ReservationValidationError):
        reservation_service.create_reservation(
            db,
            user,
            reservation_data,
        )

    mock_count.assert_not_called()
    mock_conflicts.assert_not_called()
    mock_create.assert_not_called()


def test_create_reservation_limit_exceeded(monkeypatch):
    reservation_data, user, room = create_test_data()

    (
        db,
        _,
        mock_count,
        mock_conflicts,
        mock_create,
    ) = configure_dependencies(monkeypatch, room)

    mock_count.return_value = 3

    with pytest.raises(
        reservation_service.ReservationLimitExceededError
    ):
        reservation_service.create_reservation(
            db,
            user,
            reservation_data,
        )

    mock_count.assert_called_once()
    mock_conflicts.assert_not_called()
    mock_create.assert_not_called()
    db.commit.assert_not_called()


def test_create_reservation_conflict(monkeypatch):
    reservation_data, user, room = create_test_data()

    (
        db,
        _,
        _,
        mock_conflicts,
        mock_create,
    ) = configure_dependencies(monkeypatch, room)

    mock_conflicts.return_value = [Reservation(id=10)]

    with pytest.raises(reservation_service.ReservationConflictError):
        reservation_service.create_reservation(
            db,
            user,
            reservation_data,
        )

    mock_conflicts.assert_called_once()
    mock_create.assert_not_called()
    db.commit.assert_not_called()


def test_create_reservation_rolls_back_on_database_error(monkeypatch):
    reservation_data, user, room = create_test_data()

    db, _, _, _, _ = configure_dependencies(monkeypatch, room)

    db.commit.side_effect = Exception("Erro no banco")

    with pytest.raises(Exception, match="Erro no banco"):
        reservation_service.create_reservation(
            db,
            user,
            reservation_data,
        )

    db.commit.assert_called_once()
    db.rollback.assert_called_once()
    db.refresh.assert_not_called()


def test_create_reservation_converts_exclusion_violation(monkeypatch):
    reservation_data, user, room = create_test_data()

    db, _, _, _, _ = configure_dependencies(monkeypatch, room)

    original_error = SimpleNamespace(
        diag=SimpleNamespace(
            constraint_name="no_overlapping_active_reservations"
        )
    )

    db.commit.side_effect = IntegrityError(
        "INSERT INTO reservations",
        {},
        original_error,
    )

    with pytest.raises(reservation_service.ReservationConflictError):
        reservation_service.create_reservation(
            db,
            user,
            reservation_data,
        )

    db.rollback.assert_called_once()


def test_create_reservation_reraises_other_integrity_errors(monkeypatch):
    reservation_data, user, room = create_test_data()

    db, _, _, _, _ = configure_dependencies(monkeypatch, room)

    original_error = SimpleNamespace(
        diag=SimpleNamespace(
            constraint_name="another_constraint"
        )
    )

    db.commit.side_effect = IntegrityError(
        "INSERT INTO reservations",
        {},
        original_error,
    )

    with pytest.raises(IntegrityError):
        reservation_service.create_reservation(
            db,
            user,
            reservation_data,
        )

    db.rollback.assert_called_once()


def test_get_my_reservations_returns_only_current_user_reservations(
    monkeypatch,
):
    db = MagicMock()
    user = SimpleNamespace(id=1, role="user")
    reservations = [SimpleNamespace(id=10), SimpleNamespace(id=11)]

    mock_get = MagicMock(return_value=reservations)

    monkeypatch.setattr(
        reservation_service,
        "get_reservations_by_user",
        mock_get,
    )

    result = reservation_service.get_my_reservations(
        db,
        user,
        skip=0,
        limit=10,
    )

    assert result == reservations
    mock_get.assert_called_once_with(
        db,
        user.id,
        skip=0,
        limit=10,
    )


def test_get_all_reservations_admin_success(monkeypatch):
    db = MagicMock()
    admin = SimpleNamespace(id=1, role="admin")
    reservations = [SimpleNamespace(id=10)]

    mock_get = MagicMock(return_value=reservations)

    monkeypatch.setattr(
        reservation_service,
        "get_reservations",
        mock_get,
    )

    result = reservation_service.get_all_reservations(
        db,
        admin,
        room_id=2,
        user_id=3,
        skip=0,
        limit=20,
    )

    assert result == reservations
    mock_get.assert_called_once_with(
        db,
        room_id=2,
        user_id=3,
        start_date=None,
        end_date=None,
        skip=0,
        limit=20,
    )


def test_get_all_reservations_rejects_regular_user(monkeypatch):
    db = MagicMock()
    user = SimpleNamespace(id=1, role="user")

    mock_get = MagicMock()

    monkeypatch.setattr(
        reservation_service,
        "get_reservations",
        mock_get,
    )

    with pytest.raises(
        reservation_service.ReservationPermissionError
    ):
        reservation_service.get_all_reservations(db, user)

    mock_get.assert_not_called()


def test_cancel_reservation_success(monkeypatch):
    db = MagicMock()
    user = SimpleNamespace(id=1, role="user")

    reservation = SimpleNamespace(
        id=10,
        user_id=1,
        status="active",
        start_time=datetime.now(timezone.utc) + timedelta(hours=3),
    )

    mock_get = MagicMock(return_value=reservation)

    monkeypatch.setattr(
        reservation_service,
        "get_reservation_by_id",
        mock_get,
    )

    result = reservation_service.cancel_reservation(
        db,
        user,
        reservation.id,
    )

    assert result == reservation
    assert reservation.status == "cancelled"

    mock_get.assert_called_once_with(db, reservation.id)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(reservation)
    db.rollback.assert_not_called()


def test_cancel_reservation_admin_can_cancel_other_user_reservation(
    monkeypatch,
):
    db = MagicMock()
    admin = SimpleNamespace(id=1, role="admin")

    reservation = SimpleNamespace(
        id=10,
        user_id=2,
        status="active",
        start_time=datetime.now(timezone.utc) + timedelta(hours=3),
    )

    monkeypatch.setattr(
        reservation_service,
        "get_reservation_by_id",
        MagicMock(return_value=reservation),
    )

    result = reservation_service.cancel_reservation(
        db,
        admin,
        reservation.id,
    )

    assert result.status == "cancelled"
    db.commit.assert_called_once()


def test_cancel_reservation_rejects_non_owner(monkeypatch):
    db = MagicMock()
    user = SimpleNamespace(id=1, role="user")

    reservation = SimpleNamespace(
        id=10,
        user_id=2,
        status="active",
        start_time=datetime.now(timezone.utc) + timedelta(hours=3),
    )

    monkeypatch.setattr(
        reservation_service,
        "get_reservation_by_id",
        MagicMock(return_value=reservation),
    )

    with pytest.raises(
        reservation_service.ReservationPermissionError
    ):
        reservation_service.cancel_reservation(
            db,
            user,
            reservation.id,
        )

    db.commit.assert_not_called()


def test_cancel_reservation_not_found(monkeypatch):
    db = MagicMock()
    user = SimpleNamespace(id=1, role="user")

    monkeypatch.setattr(
        reservation_service,
        "get_reservation_by_id",
        MagicMock(return_value=None),
    )

    with pytest.raises(
        reservation_service.ReservationNotFoundError
    ):
        reservation_service.cancel_reservation(
            db,
            user,
            999,
        )

    db.commit.assert_not_called()


def test_cancel_reservation_rejects_already_cancelled(monkeypatch):
    db = MagicMock()
    user = SimpleNamespace(id=1, role="user")

    reservation = SimpleNamespace(
        id=10,
        user_id=1,
        status="cancelled",
        start_time=datetime.now(timezone.utc) + timedelta(hours=3),
    )

    monkeypatch.setattr(
        reservation_service,
        "get_reservation_by_id",
        MagicMock(return_value=reservation),
    )

    with pytest.raises(
        reservation_service.ReservationCancellationError
    ):
        reservation_service.cancel_reservation(
            db,
            user,
            reservation.id,
        )

    db.commit.assert_not_called()


def test_cancel_reservation_rejects_less_than_one_hour(monkeypatch):
    db = MagicMock()
    user = SimpleNamespace(id=1, role="user")

    reservation = SimpleNamespace(
        id=10,
        user_id=1,
        status="active",
        start_time=datetime.now(timezone.utc) + timedelta(minutes=59),
    )

    monkeypatch.setattr(
        reservation_service,
        "get_reservation_by_id",
        MagicMock(return_value=reservation),
    )

    with pytest.raises(
        reservation_service.ReservationCancellationError
    ):
        reservation_service.cancel_reservation(
            db,
            user,
            reservation.id,
        )

    db.commit.assert_not_called()


def test_cancel_reservation_exactly_one_hour_before_is_allowed(
    monkeypatch,
):
    db = MagicMock()
    user = SimpleNamespace(id=1, role="user")

    fixed_now = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)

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

    reservation = SimpleNamespace(
        id=10,
        user_id=1,
        status="active",
        start_time=fixed_now + timedelta(hours=1),
    )

    monkeypatch.setattr(
        reservation_service,
        "get_reservation_by_id",
        MagicMock(return_value=reservation),
    )

    result = reservation_service.cancel_reservation(
        db,
        user,
        reservation.id,
    )

    assert result.status == "cancelled"
    db.commit.assert_called_once()


def test_cancel_reservation_rolls_back_on_database_error(monkeypatch):
    db = MagicMock()
    user = SimpleNamespace(id=1, role="user")

    reservation = SimpleNamespace(
        id=10,
        user_id=1,
        status="active",
        start_time=datetime.now(timezone.utc) + timedelta(hours=3),
    )

    monkeypatch.setattr(
        reservation_service,
        "get_reservation_by_id",
        MagicMock(return_value=reservation),
    )

    db.commit.side_effect = Exception("Erro no banco")

    with pytest.raises(Exception, match="Erro no banco"):
        reservation_service.cancel_reservation(
            db,
            user,
            reservation.id,
        )

    assert reservation.status == "cancelled"
    db.commit.assert_called_once()
    db.rollback.assert_called_once()
    db.refresh.assert_not_called()



def test_get_room_availability_without_reservations(monkeypatch):
    db = MagicMock()
    target_date = date(2026, 12, 15)

    room = Room(
        id=1,
        name="Sala de Reunião",
        location="Bloco A",
        capacity=10,
        is_active=True,
    )

    mock_get_room = MagicMock(return_value=room)
    mock_get_reservations = MagicMock(return_value=[])

    monkeypatch.setattr(
        reservation_service,
        "get_room_by_id",
        mock_get_room,
    )

    monkeypatch.setattr(
        reservation_service,
        "get_active_reservations_by_room",
        mock_get_reservations,
    )

    result = reservation_service.get_room_availability(
        db,
        room.id,
        target_date,
    )

    assert result.room_id == room.id
    assert result.date == target_date
    assert len(result.available_intervals) == 1

    assert result.available_intervals[0].start_time == time(7, 0)
    assert result.available_intervals[0].end_time == time(20, 0)


def test_get_room_availability_with_multiple_reservations(monkeypatch):
    db = MagicMock()
    target_date = date(2026, 12, 15)

    room = SimpleNamespace(id=1)

    reservations = [
        SimpleNamespace(
            start_time=datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc),
            end_time=datetime(2026, 12, 15, 13, 0, tzinfo=timezone.utc),
        ),
        SimpleNamespace(
            start_time=datetime(2026, 12, 15, 16, 0, tzinfo=timezone.utc),
            end_time=datetime(2026, 12, 15, 17, 0, tzinfo=timezone.utc),
        ),
    ]

    monkeypatch.setattr(
        reservation_service,
        "get_room_by_id",
        MagicMock(return_value=room),
    )

    monkeypatch.setattr(
        reservation_service,
        "get_active_reservations_by_room",
        MagicMock(return_value=reservations),
    )

    result = reservation_service.get_room_availability(
        db,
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


def test_get_room_availability_with_consecutive_reservations(monkeypatch):
    db = MagicMock()
    target_date = date(2026, 12, 15)

    room = SimpleNamespace(id=1)

    reservations = [
        SimpleNamespace(
            start_time=datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc),
            end_time=datetime(2026, 12, 15, 13, 0, tzinfo=timezone.utc),
        ),
        SimpleNamespace(
            start_time=datetime(2026, 12, 15, 13, 0, tzinfo=timezone.utc),
            end_time=datetime(2026, 12, 15, 14, 0, tzinfo=timezone.utc),
        ),
    ]

    monkeypatch.setattr(
        reservation_service,
        "get_room_by_id",
        MagicMock(return_value=room),
    )

    monkeypatch.setattr(
        reservation_service,
        "get_active_reservations_by_room",
        MagicMock(return_value=reservations),
    )

    result = reservation_service.get_room_availability(
        db,
        room.id,
        target_date,
    )

    assert [
        (interval.start_time, interval.end_time)
        for interval in result.available_intervals
    ] == [
        (time(7, 0), time(9, 0)),
        (time(11, 0), time(20, 0)),
    ]


def test_get_room_availability_when_fully_occupied(monkeypatch):
    db = MagicMock()
    target_date = date(2026, 12, 15)

    room = SimpleNamespace(id=1)

    reservations = [
        SimpleNamespace(
            start_time=datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc),
            end_time=datetime(2026, 12, 15, 23, 0, tzinfo=timezone.utc),
        )
    ]

    monkeypatch.setattr(
        reservation_service,
        "get_room_by_id",
        MagicMock(return_value=room),
    )

    monkeypatch.setattr(
        reservation_service,
        "get_active_reservations_by_room",
        MagicMock(return_value=reservations),
    )

    result = reservation_service.get_room_availability(
        db,
        room.id,
        target_date,
    )

    assert result.available_intervals == []


def test_get_room_availability_reservation_outside_business_hours(
    monkeypatch,
):
    db = MagicMock()
    target_date = date(2026, 12, 15)
    room = SimpleNamespace(id=1)

    reservations = [
        SimpleNamespace(
            start_time=datetime(
                2026, 12, 15, 9, 0, tzinfo=timezone.utc
            ),
            end_time=datetime(
                2026, 12, 15, 11, 0, tzinfo=timezone.utc
            ),
        ),
        SimpleNamespace(
            start_time=datetime(
                2026, 12, 15, 22, 0, tzinfo=timezone.utc
            ),
            end_time=datetime(
                2026, 12, 16, 0, 0, tzinfo=timezone.utc
            ),
        ),
    ]

    monkeypatch.setattr(
        reservation_service,
        "get_room_by_id",
        MagicMock(return_value=room),
    )

    monkeypatch.setattr(
        reservation_service,
        "get_active_reservations_by_room",
        MagicMock(return_value=reservations),
    )

    result = reservation_service.get_room_availability(
        db,
        room.id,
        target_date,
    )

    assert [
        (interval.start_time, interval.end_time)
        for interval in result.available_intervals
    ] == [
        (time(8, 0), time(19, 0)),
    ]


def test_get_room_availability_room_not_found(monkeypatch):
    db = MagicMock()

    mock_get_reservations = MagicMock()

    monkeypatch.setattr(
        reservation_service,
        "get_room_by_id",
        MagicMock(return_value=None),
    )

    monkeypatch.setattr(
        reservation_service,
        "get_active_reservations_by_room",
        mock_get_reservations,
    )

    with pytest.raises(reservation_service.RoomNotFoundError):
        reservation_service.get_room_availability(
            db,
            999,
            date(2026, 12, 15),
        )

    mock_get_reservations.assert_not_called()


def test_get_room_availability_queries_using_utc_boundaries(monkeypatch):
    db = MagicMock()
    target_date = date(2026, 12, 15)

    room = SimpleNamespace(id=1)
    mock_get_reservations = MagicMock(return_value=[])

    monkeypatch.setattr(
        reservation_service,
        "get_room_by_id",
        MagicMock(return_value=room),
    )

    monkeypatch.setattr(
        reservation_service,
        "get_active_reservations_by_room",
        mock_get_reservations,
    )

    reservation_service.get_room_availability(
        db,
        room.id,
        target_date,
    )

    mock_get_reservations.assert_called_once_with(
        db,
        room.id,
        datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc),
        datetime(2026, 12, 15, 23, 0, tzinfo=timezone.utc),
    )
