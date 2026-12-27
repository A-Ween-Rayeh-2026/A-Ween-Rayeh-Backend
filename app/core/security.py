import hashlib
import secrets

import argon2
from argon2.exceptions import InvalidHashError, VerificationError


class PasswordHasher:
    """Hashes passwords with Argon2 and checks them. Passwords themselves are never stored."""

    def __init__(self) -> None:
        self._argon2 = argon2.PasswordHasher()
        # Checked against when the account does not exist, so that case takes as long as a real one.
        self._dummy_hash = self._argon2.hash("not a real password")

    def hash(self, password: str) -> str:
        return self._argon2.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        try:
            return self._argon2.verify(password_hash, password)
        except (VerificationError, InvalidHashError):
            return False

    def waste_check(self, password: str) -> None:
        """Spend the time of a real check, so a missing account cannot be told apart by timing."""
        self.verify(self._dummy_hash, password)


class SessionTokens:
    """Makes the random tokens sent in the session cookie, and the hashes stored in their place."""

    TOKEN_BYTES = 32

    def new(self) -> str:
        return secrets.token_urlsafe(self.TOKEN_BYTES)

    def hash(self, token: str) -> str:
        # The token is long and random, so a fast hash is enough. It hides tokens if the database
        # leaks.
        return hashlib.sha256(token.encode()).hexdigest()
