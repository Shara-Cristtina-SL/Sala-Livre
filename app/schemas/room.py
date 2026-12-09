
from pydantic import BaseModel, ConfigDict, Field, field_validator


class RoomCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    location: str = Field(min_length=1, max_length=150)
    capacity: int = Field(gt=0)

    @field_validator("name", "location")
    @classmethod
    def validate_text_fields(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Este campo não pode ser vazio.")

        return value


class RoomUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    location: str = Field(min_length=1, max_length=150)
    capacity: int = Field(gt=0)

    @field_validator("name", "location")
    @classmethod
    def validate_text_fields(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Este campo não pode ser vazio.")

        return value


class RoomStatusUpdate(BaseModel):
    is_active: bool = Field(strict=True)


class RoomResponse(BaseModel):
    id: int
    name: str
    location: str
    capacity: int
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
