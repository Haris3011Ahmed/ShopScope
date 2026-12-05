"""The ONE place that connects to PostgreSQL. Everyone imports `get_db` from here.

Transaction rule for the whole project (important, read this):
  * `get_db` gives each request its own session and NEVER commits for you.
  * The service function that finishes a piece of work calls `await db.commit()`
    exactly ONCE at the end.
  * If anything raises an error before that, the session closes and everything
    done in that request is undone. That is how a failed sale saves nothing.
"""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

engine = create_async_engine(settings.database_url, pool_pre_ping=True)

SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session

# Use this in route functions:  async def my_route(db: DbSession): ...
# (Same as Depends(get_db), written in the style ruff's B008 rule accepts.)
DbSession = Annotated[AsyncSession, Depends(get_db)]