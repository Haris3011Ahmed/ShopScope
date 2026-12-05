"""Create the very first owner account (nobody can log in until one exists).

Run from the backend folder:   uv run python -m app.auth.create_owner
"""

import asyncio
import getpass

from sqlalchemy import select

from app.auth.service import hash_password
from app.core.database import SessionLocal, engine
from app.models import ROLE_OWNER, User


async def main() -> None:
    username = input("Owner username: ").strip()
    full_name = input("Full name: ").strip()
    password = getpass.getpass("Password (8 to 72 characters, typing is hidden): ")
    repeat = getpass.getpass("Repeat password: ")

    if not username or not full_name:
        print("Username and full name cannot be empty.")
    elif not 8 <= len(password) <= 72:
        print("Password must be 8 to 72 characters long.")
    elif password != repeat:
        print("The two passwords do not match.")
    else:
        async with SessionLocal() as db:
            taken = await db.execute(select(User).where(User.username == username))
            if taken.scalar_one_or_none() is not None:
                print(f"The username {username!r} already exists.")
            else:
                db.add(
                    User(
                        username=username,
                        full_name=full_name,
                        hashed_password=await hash_password(password),
                        role=ROLE_OWNER,
                    )
                )
                await db.commit()
                print(f"Owner account {username!r} created.")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
