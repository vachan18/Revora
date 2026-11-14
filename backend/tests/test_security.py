"""Test Security Utilities."""

import pytest

from app.core.exceptions import AuthenticationError
from app.core.security import (
    Role,
    create_access_token,
    decode_access_token,
    get_password_hash,
    mask_secret,
    verify_password,
)


def test_password_hashing():
    pw = "SuperSecurePassword123!"
    hashed = get_password_hash(pw)
    assert hashed != pw
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_jwt_token_encode_decode():
    token = create_access_token(
        subject="user-12345",
        role=Role.ADMIN,
        organization_id="org-67890",
    )
    payload = decode_access_token(token)
    assert payload["sub"] == "user-12345"
    assert payload["role"] == "admin"
    assert payload["org_id"] == "org-67890"


def test_invalid_token():
    with pytest.raises(AuthenticationError):
        decode_access_token("invalid.token.string")


def test_mask_secret():
    assert mask_secret("sk-1234567890abcdef") == "sk-1...cdef"
    assert mask_secret("short") == "********"
    assert mask_secret(None) == ""

