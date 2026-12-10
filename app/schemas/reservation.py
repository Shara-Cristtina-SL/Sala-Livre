
from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ReservationCreate(BaseModel):
    room_id: int = Field(gt=0)
    start_time: datetime
    end_time: datetime

    @model_validator(mode="after")
    def validate_reservation_times(self):
        if self.start_time.tzinfo is None or self.start_time.utcoffset() is None:
            raise ValueError("O horário inicial deve possuir fuso horário.")

        if self.end_time.tzinfo is None or self.end_time.utcoffset() is None:
            raise ValueError("O horário final deve possuir fuso horário.")

        if self.end_time <= self.start_time:
            raise ValueError("O horário final deve ser posterior ao inicial.")

        return self


class ReservationResponse(BaseModel):
    id: int
    user_id: int
    room_id: int
    start_time: datetime
    end_time: datetime
    status: str

    model_config = ConfigDict(from_attributes=True)


class AvailableInterval(BaseModel):
    start_time: time
    end_time: time


class ReservationAvailabilityResponse(BaseModel):
    room_id: int
    date: date
    available_intervals: list[AvailableInterval]