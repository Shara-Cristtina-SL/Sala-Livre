
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_current_admin
from app.database.connection import get_db
from app.models.user import User

from app.schemas.common import ErrorResponse
from app.schemas.room import RoomCreate, RoomUpdate, RoomResponse, RoomStatusUpdate

from app.services.room_service import (
    create_room as create_room_service,
    list_rooms as list_rooms_service,
    update_room as update_room_service,
    update_room_status as update_room_status_service,
    RoomNotFoundError,
)


router = APIRouter(
    prefix="/rooms",
    tags=["Rooms"],
)


@router.post(
    "",
    response_model=RoomResponse,
    status_code=status.HTTP_201_CREATED,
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
def create_room(
    room_data: RoomCreate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    return create_room_service(db, room_data)


@router.get(
    "",
    response_model=list[RoomResponse],
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Autenticação necessária.",
        },
    },
)
def list_rooms(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    is_active = True if current_user.role == "user" else None

    return list_rooms_service(
        db,
        skip=skip,
        limit=limit,
        is_active=is_active,
    )


@router.put(
    "/{room_id}",
    response_model=RoomResponse,
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Autenticação necessária.",
        },
        403: {
            "model": ErrorResponse,
            "description": "Acesso permitido apenas para administradores.",
        },
        404: {
            "model": ErrorResponse,
            "description": "Sala não encontrada.",
        },
    },
)
def update_room_route(
    room_id: int,
    room_data: RoomUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    try:
        return update_room_service(db, room_id, room_data)
    except RoomNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sala não encontrada.",
        )


@router.patch(
    "/{room_id}/status",
    response_model=RoomResponse,
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Autenticação necessária.",
        },
        403: {
            "model": ErrorResponse,
            "description": "Acesso permitido apenas para administradores.",
        },
        404: {
            "model": ErrorResponse,
            "description": "Sala não encontrada.",
        },
    },
)
def update_room_status_route(
    room_id: int,
    status_data: RoomStatusUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    try:
        return update_room_status_service(db, room_id, status_data)
    except RoomNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sala não encontrada.",
        )