from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial

from app.core.constants import MIN_PASSWORD_LENGTH
from app.core.errors import (
    AccountDisabledError,
    ConflictError,
    InvalidCredentialsError,
    InvalidInputError,
    TooManyAttemptsError,
    UnauthorizedError,
)
from app.core.rate_limit import FailureLimiter
from app.core.security import AccessTokens, PasswordHasher, SignedToken
from app.models import User, UserRole
from app.repositories.user_repository import UserRepository


@dataclass(frozen=True)
class SignInLimits:
    """Failed sign-ins allowed per account (password guessing) and per network address."""

    per_email: FailureLimiter
    per_ip: FailureLimiter


@dataclass(frozen=True)
class SignedIn:
    """The signed-in user and when their sign-in ends."""

    user: User
    expires_at: datetime


@dataclass(frozen=True)
class SignIn:
    """A new sign-in. `token` is the JWT that goes into the cookie; the server keeps no copy."""

    token: str
    signed_in: SignedIn


class AuthService:
    """Signs users in, checks their tokens, and creates accounts."""

    def __init__(
        self,
        users: UserRepository,
        limits: SignInLimits,
        passwords: PasswordHasher,
        tokens: AccessTokens,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._users = users
        self._limits = limits
        self._passwords = passwords
        self._tokens = tokens
        # Tests pass their own clock; the app uses the current time in UTC.
        self._clock = clock or partial(datetime.now, UTC)

    async def sign_in(self, email: str, password: str, client_ip: str) -> SignIn:
        email = self._normalize_email(email)
        self._reject_if_limited(email, client_ip)

        user = await self._users.get_by_email(email)
        if user is None:
            self._passwords.waste_check(password)
        if user is None or not self._passwords.verify(user.password_hash, password):
            self._limits.per_email.record_failure(email)
            self._limits.per_ip.record_failure(client_ip)
            # One message for both cases, so it does not reveal which emails have an account.
            raise InvalidCredentialsError("The email or password is incorrect")

        self._limits.per_email.reset(email)
        # Only after the password is proven, so it reveals nothing to someone guessing.
        if not user.is_active:
            raise AccountDisabledError("This account is disabled")
        signed = self._tokens.issue(user, self._clock())
        return SignIn(token=signed.token, signed_in=SignedIn(user, signed.expires_at))

    async def authenticate(self, token: str) -> SignedIn:
        """Return who the token belongs to. The user is read again on every request, so a
        disabled account is refused at once instead of when its token expires."""
        signed = self._tokens.read(token)
        user = await self._owner_of(signed)
        if user is None or signed is None:
            raise UnauthorizedError("Sign in to continue")
        if not user.is_active:
            raise AccountDisabledError("This account is disabled")
        return SignedIn(user, signed.expires_at)

    async def sign_out(self, token: str) -> None:
        """Make the token useless, and every other token of its user with it. A token that no
        longer works is ignored, so signing out twice is harmless."""
        signed = self._tokens.read(token)
        user = await self._owner_of(signed)
        if user is not None:
            await self._users.end_sign_ins(user)

    async def create_user(self, email: str, password: str, role: UserRole) -> User:
        email = self._normalize_email(email)
        if len(password) < MIN_PASSWORD_LENGTH:
            raise InvalidInputError(f"The password needs at least {MIN_PASSWORD_LENGTH} characters")
        if await self._users.get_by_email(email) is not None:
            raise ConflictError(f"An account with the email '{email}' already exists")
        user = User(email=email, password_hash=self._passwords.hash(password), role=role)
        await self._users.add(user)
        return user

    async def _owner_of(self, signed: SignedToken | None) -> User | None:
        """The user the token belongs to, or None if the token is invalid or was signed out."""
        if signed is None:
            return None
        user = await self._users.get(signed.user_id)
        if user is None or user.token_version != signed.version:
            return None
        return user

    def _reject_if_limited(self, email: str, client_ip: str) -> None:
        wait = max(
            self._limits.per_email.seconds_until_allowed(email),
            self._limits.per_ip.seconds_until_allowed(client_ip),
        )
        if wait:
            raise TooManyAttemptsError(wait)

    @staticmethod
    def _normalize_email(email: str) -> str:
        return email.strip().lower()
