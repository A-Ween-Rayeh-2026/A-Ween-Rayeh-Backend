from datetime import UTC, datetime, timedelta

import jwt

from app.core.security import AccessTokens, PasswordHasher
from app.models import User, UserRole

passwords = PasswordHasher()
SECRET = "a test secret that is at least 32 bytes long"
tokens = AccessTokens(SECRET, timedelta(hours=8))
ADMIN = User(id=7, email="admin@example.com", role=UserRole.ADMIN, token_version=3)


def test_a_hashed_password_checks_out_but_is_not_stored_as_is() -> None:
    password_hash = passwords.hash("correct horse battery")

    assert "correct horse battery" not in password_hash
    assert passwords.verify(password_hash, "correct horse battery")


def test_a_wrong_password_or_a_broken_hash_does_not_check_out() -> None:
    password_hash = passwords.hash("correct horse battery")

    assert not passwords.verify(password_hash, "wrong horse battery")
    assert not passwords.verify("not a hash", "correct horse battery")


def test_a_token_reads_back_as_its_user_version_and_expiry() -> None:
    now = datetime.now(UTC)
    issued = tokens.issue(ADMIN, now)

    read = tokens.read(issued.token)

    assert read is not None
    assert read.user_id == 7
    assert read.version == 3
    assert read.expires_at == issued.expires_at == now.replace(microsecond=0) + timedelta(hours=8)


def test_an_expired_token_does_not_read() -> None:
    old = tokens.issue(ADMIN, datetime.now(UTC) - timedelta(hours=9))

    assert tokens.read(old.token) is None


def test_a_changed_or_foreign_token_does_not_read() -> None:
    token = tokens.issue(ADMIN, datetime.now(UTC)).token
    foreign = AccessTokens("another secret that is at least 32 bytes", timedelta(hours=8))

    assert tokens.read(token[:-2] + "xx") is None
    assert tokens.read(foreign.issue(ADMIN, datetime.now(UTC)).token) is None
    assert tokens.read("not a token") is None


def test_a_token_without_a_version_does_not_read() -> None:
    claims = {"sub": "7", "iat": datetime.now(UTC), "exp": datetime.now(UTC) + timedelta(hours=1)}

    assert tokens.read(jwt.encode(claims, SECRET, algorithm="HS256")) is None


def test_an_unsigned_token_does_not_read() -> None:
    claims = {
        "sub": "7",
        "ver": 3,
        "iat": datetime.now(UTC),
        "exp": datetime.now(UTC) + timedelta(hours=1),
    }

    assert tokens.read(jwt.encode(claims, key=None, algorithm="none")) is None
