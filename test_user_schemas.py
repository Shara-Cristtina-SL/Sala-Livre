from app.schemas.user import UserCreate, UserLogin, UserResponse


def test_user_create():
    user = UserCreate(
        name="Maria",
        email="maria@email.com",
        password="12345678",
    )

    assert user.name == "Maria"
    assert user.email == "maria@email.com"
    assert not hasattr(user, "role")


def test_user_login():
    user = UserLogin(
        email="maria@email.com",
        password="12345678",
    )

    assert user.email == "maria@email.com"


def test_user_response():
    user = UserResponse(
        id=1,
        name="Maria",
        email="maria@email.com",
        role="user",
        is_active=True,
    )

    assert user.id == 1
    assert user.role == "user"
    assert not hasattr(user, "password")
    assert not hasattr(user, "password_hash")