"""Creates an admin account. Admins cannot sign up through the API.

Run with `python -m app.create_admin admin@example.com`; it asks for the password.
"""

import argparse
import asyncio
import getpass
import sys

from app.core.database import engine, session_factory
from app.core.errors import AppError
from app.models import UserRole
from app.routers.security import get_auth_service


class CreateAdminCommand:
    """The command line tool: reads the email, asks for the password twice, stores an admin."""

    def run(self) -> None:
        email = self._read_email()
        try:
            asyncio.run(self._create(email, self._ask_password()))
        except AppError as error:
            sys.exit(error.message)

    def _read_email(self) -> str:
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        parser.add_argument("email")
        return parser.parse_args().email

    def _ask_password(self) -> str:
        try:
            password = getpass.getpass("Password: ")
            repeated = getpass.getpass("Repeat the password: ")
        except EOFError:
            sys.exit("No password was typed. Run the command in a terminal")
        if repeated != password:
            sys.exit("The passwords do not match")
        return password

    async def _create(self, email: str, password: str) -> None:
        async with session_factory() as session:
            admin = await get_auth_service(session).create_user(email, password, UserRole.ADMIN)
        await engine.dispose()
        print(f"Created admin {admin.email}")


if __name__ == "__main__":
    CreateAdminCommand().run()
