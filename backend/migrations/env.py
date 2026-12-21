import asyncio

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from app import models  # noqa: F401
from app.db import Base, _url

target_metadata = Base.metadata


def _run(conn):
    context.configure(connection=conn, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def main():
    eng = create_async_engine(_url())
    async with eng.connect() as c:
        await c.run_sync(_run)
    await eng.dispose()


asyncio.run(main())
