
import pytest
from datetime import datetime
from pydantic import ValidationError

from app.schemas.reservation import (
    ReservationCreate,
    ReservationResponse,
)


def test_reservation_create():
    reservation = ReservationCreate(
        room_id=1,
        start_time="2026-12-08T09:00:00-03:00",
        end_time="2026-12-08T10:00:00-03:00",
    )

    assert reservation.room_id == 1
    assert reservation.start_time.hour == 9
    assert reservation.end_time.hour == 10
    assert reservation.start_time.utcoffset().total_seconds() == -10800


@pytest.mark.parametrize("room_id", [0, -1])
def test_reservation_create_rejects_invalid_room_id(room_id):
    with pytest.raises(ValidationError):
        ReservationCreate(
            room_id=room_id,
            start_time="2026-12-08T09:00:00-03:00",
            end_time="2026-12-08T10:00:00-03:00",
        )


def test_reservation_create_rejects_start_without_timezone():
    with pytest.raises(ValidationError):
        ReservationCreate(
            room_id=1,
            start_time="2026-12-08T09:00:00",
            end_time="2026-12-08T10:00:00-03:00",
        )


def test_reservation_create_rejects_end_without_timezone():
    with pytest.raises(ValidationError):
        ReservationCreate(
            room_id=1,
            start_time="2026-12-08T09:00:00-03:00",
            end_time="2026-12-08T10:00:00",
        )


@pytest.mark.parametrize(
    ("start_time", "end_time"),
    [
        ("2026-12-08T10:00:00-03:00", "2026-12-08T09:00:00-03:00"),
        ("2026-12-08T09:00:00-03:00", "2026-12-08T09:00:00-03:00"),
    ],
)
def test_reservation_create_rejects_invalid_time_order(start_time, end_time):
    with pytest.raises(ValidationError):
        ReservationCreate(
            room_id=1,
            start_time=start_time,
            end_time=end_time,
        )


def test_reservation_response():
    reservation = ReservationResponse(
        id=1,
        user_id=10,
        room_id=2,
        start_time=datetime.fromisoformat("2026-12-08T09:00:00-03:00"),
        end_time=datetime.fromisoformat("2026-12-08T10:00:00-03:00"),
        status="active",
    )

    assert reservation.id == 1
    assert reservation.user_id == 10
    assert reservation.room_id == 2
    assert reservation.status == "active"
