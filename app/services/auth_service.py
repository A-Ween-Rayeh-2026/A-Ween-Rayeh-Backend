from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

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
from app.models import Admin, AdminSession
from app.repositories.admin_repository import AdminRepository, AdminSessionRepository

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
    session: AdminSession


def normalize_email(email: str) -> str:
    return email.strip().lower()


def utc_now() -> datetime:
    return datetime.now(UTC)


class AuthService:
    """Signs admins in and out, and checks their sessions."""

    def __init__(
        self,
        admins: AdminRepository,
        sessions: AdminSessionRepository,
        limits: SignInLimits,
        passwords: PasswordHasher,
        tokens: SessionTokens,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._admins = admins
        self._sessions = sessions
        self._limits = limits
        self._passwords = passwords
        self._tokens = tokens
        self._clock = clock

    async def sign_in(self, email: str, password: str, client_ip: str) -> SignIn:
        email = normalize_email(email)
        self._reject_if_limited(email, client_ip)

        admin = await self._admins.get_by_email(email)
        if admin is None:
            self._passwords.waste_check(password)
        if admin is None or not self._passwords.verify(admin.password_hash, password):
            self._limits.per_email.record_failure(email)
            self._limits.per_ip.record_failure(client_ip)
            # One message for both cases, so it does not reveal which emails belong to admins.
            raise InvalidCredentialsError("The email or password is incorrect")

        self._limits.per_email.reset(email)
        # Only after the password is proven, so it reveals nothing to someone guessing.
        if not admin.is_active:
            raise AccountDisabledError("This admin account is disabled")
        return await self._start_session(admin)

    async def authenticate(self, token: str) -> AdminSession:
        """Return the valid session for this token and mark it as used."""
        admin_session = await self._sessions.get_by_token_hash(self._tokens.hash(token))
        now = self._clock()
        if admin_session is None or not _is_within_its_lifetime(admin_session, now):
            raise UnauthorizedError("Sign in to continue")
        if not admin_session.admin.is_active:
            await self._sessions.delete(admin_session)
            raise AccountDisabledError("This admin account is disabled")
        admin_session.last_used_at = now
        await self._sessions.save()
        return admin_session

    async def sign_out(self, token: str) -> None:
        admin_session = await self._sessions.get_by_token_hash(self._tokens.hash(token))
        if admin_session is not None:
            await self._sessions.delete(admin_session)

    async def create_admin(self, email: str, password: str) -> Admin:
        email = normalize_email(email)
        if len(password) < MIN_PASSWORD_LENGTH:
            raise InvalidInputError(f"The password needs at least {MIN_PASSWORD_LENGTH} characters")
        if await self._admins.get_by_email(email) is not None:
            raise ConflictError(f"An admin with the email '{email}' already exists")
        admin = Admin(email=email, password_hash=self._passwords.hash(password))
        await self._admins.add(admin)
        return admin

    def _reject_if_limited(self, email: str, client_ip: str) -> None:
        wait = max(
            self._limits.per_email.seconds_until_allowed(email),
            self._limits.per_ip.seconds_until_allowed(client_ip),
        )
        if wait:
            raise TooManyAttemptsError(wait)

    async def _start_session(self, admin: Admin) -> SignIn:
        now = self._clock()
        await self._sessions.delete_expired(admin.id, now)
        token = self._tokens.new()
        admin_session = AdminSession(
            admin=admin,
            token_hash=self._tokens.hash(token),
            created_at=now,
            last_used_at=now,
            expires_at=now + SESSION_LIFETIME,
        )
        await self._sessions.add(admin_session)
        return SignIn(token=token, session=admin_session)


def _is_within_its_lifetime(admin_session: AdminSession, now: datetime) -> bool:
    return (
        now < admin_session.expires_at and now < admin_session.last_used_at + SESSION_IDLE_TIMEOUT
    )
