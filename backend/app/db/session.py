from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.outbox import Outbox, outbox_var

# Supabase transaction pooler (PgBouncer, port 6543) does not support session-level
# prepared statements, so disable asyncpg's prepared statement cache there.
_connect_args = (
    {"statement_cache_size": 0} if ".pooler.supabase.com" in settings.database_url else {}
)

engine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,
    connect_args=_connect_args,
)
async_session_maker = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with async_session_maker() as session:
        token = outbox_var.set(Outbox(session))
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            outbox_var.reset(token)


def get_outbox() -> Outbox:
    outbox = outbox_var.get()
    if outbox is None:
        raise RuntimeError("Outbox is not initialized")
    return outbox
