import asyncio

from app.db.session import async_session_maker
from app.seed.seed import run_seed


async def main() -> None:
    async with async_session_maker() as session:
        await run_seed(session)


if __name__ == "__main__":
    asyncio.run(main())
