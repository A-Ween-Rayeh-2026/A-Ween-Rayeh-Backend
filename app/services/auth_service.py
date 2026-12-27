from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial

from app.core.errors import (
    AccountDisabledError,
    ConflictError,
    InvalidCredentialsError,
    InvalidInputError,
    TooManyAttemptsError,
    UnauthorizedError,
)
from app.core.rate_limit import FailureLimiter
from app.core.security import PasswordHasher, SessionTokens
from app.models import User, UserRole, UserSession
from app.repositories.user_repository import UserRepository, UserSessionRepository

SESSION_LIFETIME = timedelta(hours=8)
SESSION_IDLE_TIMEOUT = timedelta(hours=1)
MIN_PASSWORD_LENGTH = 12


@dataclass(frozen=True)
class SignInLimits:
    """Failed sign-ins allowed per account (password guessing) and per network address."""

    per_email: FailureLimiter
    per_ip: FailureLimiter


@dataclass(frozen=True)
class SignIn:
    """A new session. `token` goes into the cookie and is never stored."""

    token: str
    session: UserSession


class AuthService:
    """Signs users in and out, checks their sessions, and creates accounts."""

    def __init__(
        self,
        users: UserRepository,
        sessions: UserSessionRepository,
        limits: SignInLimits,
        passwords: PasswordHasher,
        tokens: SessionTokens,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._users = users
        self._sessions = sessions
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
        return await self._start_session(user)

    async def authenticate(self, token: str) -> UserSession:
        """Return the valid session for this token and mark it as used."""
        user_session = await self._sessions.get_by_token_hash(self._tokens.hash(token))
        now = self._clock()
        if user_session is None or not self._is_within_its_lifetime(user_session, now):
            raise UnauthorizedError("Sign in to continue")
        if not user_session.user.is_active:
            await self._sessions.delete(user_session)
            raise AccountDisabledError("This account is disabled")
        user_session.last_used_at = now
        await self._sessions.save()
        return user_session

    async def sign_out(self, token: str) -> None:
        user_session = await self._sessions.get_by_token_hash(self._tokens.hash(token))
        if user_session is not None:
            await self._sessions.delete(user_session)

    async def create_user(self, email: str, password: str, role: UserRole) -> User:
        email = self._normalize_email(email)
        if len(password) < MIN_PASSWORD_LENGTH:
            raise InvalidInputError(f"The password needs at least {MIN_PASSWORD_LENGTH} characters")
        if await self._users.get_by_email(email) is not None:
            raise ConflictError(f"An account with the email '{email}' already exists")
        user = User(email=email, password_hash=self._passwords.hash(password), role=role)
        await self._users.add(user)
        return user

    def _reject_if_limited(self, email: str, client_ip: str) -> None:
        wait = max(
            self._limits.per_email.seconds_until_allowed(email),
            self._limits.per_ip.seconds_until_allowed(client_ip),
        )
        if wait:
            raise TooManyAttemptsError(wait)

    async def _start_session(self, user: User) -> SignIn:
        now = self._clock()
        await self._sessions.delete_expired(user.id, now)
        token = self._tokens.new()
        user_session = UserSession(
            user=user,
            token_hash=self._tokens.hash(token),
            created_at=now,
            last_used_at=now,
            expires_at=now + SESSION_LIFETIME,
        )
        await self._sessions.add(user_session)
        return SignIn(token=token, session=user_session)

    @staticmethod
    def _normalize_email(email: str) -> str:
        return email.strip().lower()

    @staticmethod
    def _is_within_its_lifetime(user_session: UserSession, now: datetime) -> bool:
        return (
            now < user_session.expires_at and now < user_session.last_used_at + SESSION_IDLE_TIMEOUT
        )
