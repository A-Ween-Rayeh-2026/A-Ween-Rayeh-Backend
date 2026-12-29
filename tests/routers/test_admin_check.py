from datetime import UTC, datetime

import pytest

from app.core.errors import ForbiddenError
from app.models import User, UserRole
from app.routers.security import require_admin
from app.services.auth_service import SignedIn


def session_of(role: str) -> SignedIn:
    return SignedIn(User(email="someone@example.com", role=role), datetime.now(UTC))


def test_an_admin_passes_the_admin_check() -> None:
    current = session_of(UserRole.ADMIN)

    assert require_admin(current) is current


def test_a_signed_in_user_who_is_not_an_admin_is_forbidden() -> None:
    # Only the admin role exists today; this stands for any role added later.
    with pytest.raises(ForbiddenError):
        require_admin(session_of("viewer"))
