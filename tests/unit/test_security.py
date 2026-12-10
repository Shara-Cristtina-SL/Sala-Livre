from datetime import timedelta
import jwt
import pytest

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

def test_hash_password_returns_different_value():
    password = "senha_segura_123"

    hashed_password = hash_password(password)

    assert hashed_password != password


def test_hash_password_generates_different_hashes():
    password = "senha_segura_123"

    hash1 = hash_password(password)
    hash2 = hash_password(password)

    assert hash1 != hash2


def test_verify_password_with_correct_password():
    password = "senha_segura_123"
    hashed_password = hash_password(password)

    assert verify_password(password, hashed_password) is True


def test_verify_password_with_incorrect_password():
    password = "senha_segura_123"
    hashed_password = hash_password(password)

    assert verify_password("senha_errada", hashed_password) is False


def test_create_and_decode_access_token():
    token = create_access_token({"sub": "1"})

    payload = decode_access_token(token)

    assert payload["sub"] == "1"
    assert "exp" in payload


def test_decode_expired_token():
    token = create_access_token(
        {"sub": "1"},
        expires_delta=timedelta(seconds=-1),
    )

    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token)


def test_decode_invalid_token():
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token("token-invalido")