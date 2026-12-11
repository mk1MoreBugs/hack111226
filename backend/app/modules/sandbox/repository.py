import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.sandbox.models import (
    SandboxDataset,
    SandboxRun,
    SandboxRunResult,
    SandboxValidation,
)


class SandboxRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_datasets(self) -> list[SandboxDataset]:
        result = await self.session.execute(
            select(SandboxDataset)
            .where(SandboxDataset.is_deleted.is_(False))
            .order_by(SandboxDataset.created_at)
        )
        return list(result.scalars())

    async def get_dataset(self, dataset_id: uuid.UUID) -> SandboxDataset | None:
        return await self.session.get(SandboxDataset, dataset_id)

    async def create_run(self, run: SandboxRun) -> SandboxRun:
        self.session.add(run)
        await self.session.flush()
        return run

    async def get_run(self, run_id: uuid.UUID) -> SandboxRun | None:
        result = await self.session.execute(
            select(SandboxRun)
            .options(selectinload(SandboxRun.result), selectinload(SandboxRun.validation))
            .where(SandboxRun.id == run_id, SandboxRun.is_deleted.is_(False))
        )
        return result.scalar_one_or_none()

    async def create_result(self, result: SandboxRunResult) -> SandboxRunResult:
        self.session.add(result)
        await self.session.flush()
        return result

    async def create_validation(self, validation: SandboxValidation) -> SandboxValidation:
        self.session.add(validation)
        await self.session.flush()
        return validation

    async def get_validation(self, run_id: uuid.UUID) -> SandboxValidation | None:
        result = await self.session.execute(
            select(SandboxValidation).where(SandboxValidation.run_id == run_id)
        )
        return result.scalar_one_or_none()
