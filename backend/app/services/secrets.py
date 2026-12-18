"""
Symmetric secret encryption utilities.

Encrypts sensitive data at rest using Fernet (AES-128 in CBC mode with HMAC)
derived from the configured ``encryption_key`` setting. Encrypted values are
stored as Fernet tokens (base64-encoded ciphertext).
"""

import base64
import hashlib
from typing import Optional

from cryptography.fernet import Fernet

from app.core.config import settings


class EncryptionService:
    """Symmetric encryption for sensitive fields at rest."""

    def __init__(self, key: Optional[str] = None):
        raw_key = key or settings.encryption_key
        derived = hashlib.sha256(raw_key.encode()).digest()
        fernet_key = base64.urlsafe_b64encode(derived)
        self._fernet = Fernet(fernet_key)

    def encrypt(self, value: str) -> str:
        """Encrypt a plaintext string, returning a base64 Fernet token."""
        return self._fernet.encrypt(value.encode("utf-8")).decode("utf-8")

    def decrypt(self, token: str) -> str:
        """Decrypt a Fernet token back to the original plaintext string."""
        return self._fernet.decrypt(token.encode("utf-8")).decode("utf-8")


# Module-level singleton for application-wide use.
_encryption_service = EncryptionService()


def encrypt_secret(value: str) -> str:
    return _encryption_service.encrypt(value)


def decrypt_secret(token: str) -> str:
    return _encryption_service.decrypt(token)
