from fastapi import APIRouter, Depends

from app.api.dependencies import get_current_user
from app.models.user import User
from app.schemas.common import ErrorResponse
from app.schemas.user import UserResponse


router = APIRouter(
    prefix="/users",
    tags=["Users"],
)


@router.get(
    "/me",
    response_model=UserResponse,
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Autenticação necessária.",
        },
    },
)
def get_me(
    current_user: User = Depends(get_current_user),
):
    return current_user