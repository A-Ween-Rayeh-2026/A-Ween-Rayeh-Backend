from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import argon2
import jwt
from argon2.exceptions import InvalidHashError, VerificationError

from app.models import User


@dataclass(frozen=True)
class SignedToken:
    """A sign-in token and what it says: whose it is, its version and when it stops working."""

    token: str
    user_id: int
    version: int
    expires_at: datetime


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


class AccessTokens:
    """Signs the JWT sent in the sign-in cookie, and reads it back.

    The token is signed, not encrypted: anyone holding it can read the user id and role, but nobody
    can change them or make a new token without the secret.
    """

    ALGORITHM = "HS256"

    def __init__(self, secret: str, lifetime: timedelta) -> None:
        self._secret = secret
        self._lifetime = lifetime

    def issue(self, user: User, now: datetime) -> SignedToken:
        # JWT times are whole seconds, so the expiry given here matches the one read back later.
        now = now.replace(microsecond=0)
        expires_at = now + self._lifetime
        claims = {
            "sub": str(user.id),
            "role": user.role,
            "ver": user.token_version,
            "iat": now,
            "exp": expires_at,
        }
        token = jwt.encode(claims, self._secret, algorithm=self.ALGORITHM)
        return SignedToken(
            token=token, user_id=user.id, version=user.token_version, expires_at=expires_at
        )

    def read(self, token: str) -> SignedToken | None:
        """The token's content, or None if it is broken, signed with another secret or expired."""
        try:
            claims = jwt.decode(
                token,
                self._secret,
                algorithms=[self.ALGORITHM],
                options={"require": ["sub", "ver", "iat", "exp"]},
            )
            user_id = int(claims["sub"])
            version = int(claims["ver"])
        except (jwt.InvalidTokenError, ValueError, TypeError):
            return None
        return SignedToken(
            token=token,
            user_id=user_id,
            version=version,
            expires_at=datetime.fromtimestamp(claims["exp"], UTC),
        )
