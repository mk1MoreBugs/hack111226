"""Идемпотентный ремонт дорожных карт: у каждого живого пилота должно быть три этапа.

Кабинет заказчика рисует дорожную карту только по этапам пилота. Если пилот появился
из старого датасета или ручных правок БД без ``milestones`` (или без ``roadmap_snapshot``),
заявка выглядит как «Исполнитель выбран», но без карты. Проход добирает недостающие
этапы по тому же шаблону, что и назначение исполнителя, и восстанавливает снапшот.

Повторный запуск ничего не создаёт: этапы ищем по ``(pilot_id, seq)`` с учётом
soft-deleted записей, иначе сломается уникальный индекс.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.diagnostic.models import Lead
from app.modules.pilots_escrow.models import Milestone, Pilot
from app.modules.roadmap.infra.stub import TemplateRoadmapBuilder

PENDING_STATUS = "pending"


def _money(value: Decimal | float | int) -> Decimal:
    """Деньги в БД — numeric(14,2): округляем так же, как сервис пилотов."""
    return Decimal(str(value)).quantize(Decimal("0.01"))


async def run_roadmap_repair_seed(session: AsyncSession) -> None:
    """Гарантирует живым пилотам полный набор этапов и снапшот дорожной карты."""
    pilots = (await session.execute(select(Pilot).where(Pilot.is_deleted.is_(False)))).scalars()

    builder = TemplateRoadmapBuilder()
    repaired = 0
    for pilot in pilots:
        lead = await session.get(Lead, pilot.lead_id)
        if lead is None:
            continue

        existing = (
            await session.execute(select(Milestone).where(Milestone.pilot_id == pilot.id))
        ).scalars()
        by_seq = {milestone.seq: milestone for milestone in existing}
        snapshot_stages = list((pilot.roadmap_snapshot or {}).get("stages") or [])
        if len(by_seq) >= 3 and len(snapshot_stages) >= 3:
            continue

        plan = await builder.build(lead.industry, lead.pain, lead.target_kpis, float(pilot.budget))
        budget = _money(pilot.budget)
        stages: list[dict] = []
        changed = False
        for index, stage in enumerate(plan.stages, start=1):
            tranche_amount = _money(budget * Decimal(str(stage.tranche_ratio)))
            stages.append(
                {
                    "name": stage.name,
                    "description": stage.description,
                    "target_kpis": stage.target_kpis,
                    "tranche_ratio": stage.tranche_ratio,
                    "tranche_amount": float(tranche_amount),
                }
            )
            if index in by_seq:
                continue
            session.add(
                Milestone(
                    pilot_id=pilot.id,
                    seq=index,
                    name=stage.name,
                    description=stage.description,
                    target_kpis=stage.target_kpis,
                    tranche_amount=tranche_amount,
                    tranche_ratio=Decimal(str(stage.tranche_ratio)),
                    status=PENDING_STATUS,
                )
            )
            changed = True

        if changed or len(snapshot_stages) < len(stages):
            pilot.roadmap_snapshot = {"stages": stages}
            repaired += 1

    if repaired == 0:
        print("Roadmap repair seed: nothing to fix")
        return

    await session.commit()
    print(f"Roadmap repair seed: восстановлено {repaired} дорожных карт")
