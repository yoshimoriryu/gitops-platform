import time
import pytest
from jose import jwt

from app.config import settings
from app.services.auth import create_access_token, decode_access_token


def test_create_and_decode_token():
    token = create_access_token(user_id=1, email="pm@example.com", role="pm")
    payload = decode_access_token(token)
    assert payload["sub"] == "1"
    assert payload["email"] == "pm@example.com"
    assert payload["role"] == "pm"


def test_token_has_expiry():
    token = create_access_token(user_id=1, email="pm@example.com", role="pm")
    payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    assert "exp" in payload
    assert payload["exp"] > time.time()


def test_decode_invalid_token_raises():
    with pytest.raises(ValueError, match="Invalid token"):
        decode_access_token("not.a.valid.token")


def test_decode_tampered_token_raises():
    token = create_access_token(user_id=1, email="pm@example.com", role="pm")
    tampered = token[:-5] + "XXXXX"
    with pytest.raises(ValueError, match="Invalid token"):
        decode_access_token(tampered)


def test_different_users_get_different_tokens():
    t1 = create_access_token(user_id=1, email="a@example.com", role="pm")
    t2 = create_access_token(user_id=2, email="b@example.com", role="pm")
    assert t1 != t2
