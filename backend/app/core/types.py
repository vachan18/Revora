"""Custom SQLAlchemy Types for Database Encryption at Rest."""

from typing import Any, Optional

from sqlalchemy import String, TypeDecorator

from app.core.security import decrypt_secret, encrypt_secret


class EncryptedString(TypeDecorator):
    """SQLAlchemy TypeDecorator that transparently encrypts strings before writing
    to the database and decrypts them upon retrieval, using Fernet AES encryption.
    """

    impl = String
    cache_ok = True

    def __init__(self, length: int = 1000, **kwargs: Any):
        super().__init__(length, **kwargs)

    def process_bind_param(self, value: Optional[str], dialect: Any) -> Optional[str]:
        if value is None:
            return None
        return encrypt_secret(value)

    def process_result_value(self, value: Optional[str], dialect: Any) -> Optional[str]:
        if value is None:
            return None
        return decrypt_secret(value)
