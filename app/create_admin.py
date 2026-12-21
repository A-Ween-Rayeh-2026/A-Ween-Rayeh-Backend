"""Creates an admin account. Admins cannot sign up through the API.

Run with `python -m app.create_admin admin@example.com`; it asks for the password.
"""

import argparse
import asyncio
import getpass
import sys

from app.core.database import engine, session_factory
from app.core.errors import AppError
from app.routers.security import get_auth_service


async def create_admin(email: str, password: str) -> None:
    async with session_factory() as session:
        admin = await get_auth_service(session).create_admin(email, password)
    await engine.dispose()
    print(f"Created admin {admin.email}")


def ask_password() -> str:
    try:
        password = getpass.getpass("Password: ")
        repeated = getpass.getpass("Repeat the password: ")
    except EOFError:
        sys.exit("No password was typed. Run the command in a terminal")
    if repeated != password:
        sys.exit("The passwords do not match")
    return password


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("email")
    email = parser.parse_args().email
    try:
        asyncio.run(create_admin(email, ask_password()))
    except AppError as error:
        sys.exit(error.message)


if __name__ == "__main__":
    main()
