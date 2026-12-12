import asyncio

# Registers every model module in Base.metadata (needed for the seed flushes).
from app.db import registry  # noqa: F401
from app.db.session import async_session_maker
from app.seed.contractors import run_contractors_seed
from app.seed.demo_completed_pilot import run_demo_completed_pilot_seed
from app.seed.demo_lead import run_demo_lead_seed
from app.seed.demo_selected_pilot import run_demo_selected_pilot_seed
from app.seed.repair_roadmaps import run_roadmap_repair_seed
from app.seed.seed import run_seed


async def main() -> None:
    async with async_session_maker() as session:
        await run_seed(session)
        await run_contractors_seed(session)
        await run_demo_lead_seed(session)
        await run_demo_completed_pilot_seed(session)
        await run_demo_selected_pilot_seed(session)
        await run_roadmap_repair_seed(session)


if __name__ == "__main__":
    asyncio.run(main())
