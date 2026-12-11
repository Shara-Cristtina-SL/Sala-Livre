
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_current_admin
from app.database.connection import get_db
from app.models.user import User

from app.schemas.common import ErrorResponse
from app.schemas.reservation import (
    ReservationCreate,
    ReservationResponse,
    ReservationAvailabilityResponse,
)

from app.services.reservation_service import (
    create_reservation as create_reservation_service,
    get_my_reservations as get_my_reservations_service,
    get_all_reservations as get_all_reservations_service,
    cancel_reservation as cancel_reservation_service,
    get_room_availability as get_room_availability_service,
    RoomNotFoundError,
    InactiveRoomError,
    ReservationConflictError,
    ReservationValidationError,
    ReservationLimitExceededError,
    ReservationNotFoundError,
    ReservationPermissionError,
    ReservationCancellationError,
)


router = APIRouter(
    prefix="/reservations",
    tags=["Reservations"],
)


@router.post(
    "",
    response_model=ReservationResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Autenticação necessária.",
        },
        404: {
            "model": ErrorResponse,
            "description": "Sala não encontrada.",
        },
        409: {
            "model": ErrorResponse,
            "description": (
                "Sala inativa, conflito de horário ou limite de reservas atingido."
            ),
        },
    },
)
def create_reservation(
    reservation_data: ReservationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return create_reservation_service(
            db,
            current_user,
            reservation_data,
        )
    except RoomNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sala não encontrada.",
        )
    except InactiveRoomError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Não é possível reservar uma sala inativa.",
        )
    except ReservationConflictError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma reserva para esse horário.",
        )
    except ReservationValidationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        )
    except ReservationLimitExceededError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="O limite de reservas futuras ativas foi atingido.",
        )


@router.get(
    "/me",
    response_model=list[ReservationResponse],
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Autenticação necessária.",
        },
    },
)
def get_my_reservations(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_my_reservations_service(
        db,
        current_user,
        skip=skip,
        limit=limit,
    )


@router.get(
    "",
    response_model=list[ReservationResponse],
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Autenticação necessária.",
        },
        403: {
            "model": ErrorResponse,
            "description": "Acesso permitido apenas para administradores.",
        },
    },
)
def get_all_reservations(
    room_id: int | None = Query(default=None, gt=0),
    user_id: int | None = Query(default=None, gt=0),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    return get_all_reservations_service(
        db,
        current_admin,
        room_id=room_id,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/availability",
    response_model=ReservationAvailabilityResponse,
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Autenticação necessária.",
        },
        404: {
            "model": ErrorResponse,
            "description": "Sala não encontrada.",
        },
    },
)
def get_room_availability(
    room_id: int = Query(..., gt=0),
    target_date: date = Query(..., alias="date"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return get_room_availability_service(
            db,
            room_id,
            target_date,
        )
    except RoomNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sala não encontrada.",
        )


@router.patch(
    "/{reservation_id}/cancel",
    response_model=ReservationResponse,
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Autenticação necessária.",
        },
        403: {
            "model": ErrorResponse,
            "description": "Sem permissão para cancelar esta reserva.",
        },
        404: {
            "model": ErrorResponse,
            "description": "Reserva não encontrada.",
        },
        409: {
            "model": ErrorResponse,
            "description": "Cancelamento não permitido.",
        },
    },
)
def cancel_reservation(
    reservation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return cancel_reservation_service(
            db,
            current_user,
            reservation_id,
        )
    except ReservationNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reserva não encontrada.",
        )
    except ReservationPermissionError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem permissão para cancelar esta reserva.",
        )
    except ReservationCancellationError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )
