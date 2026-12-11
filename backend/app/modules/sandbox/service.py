import uuid
import zlib
from datetime import UTC, datetime

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.core.events import Event
from app.core.models import User
from app.core.outbox import Outbox
from app.core.security import get_current_user
from app.db.session import get_outbox, get_session
from app.modules.pilots_escrow.models import Milestone, Pilot
from app.modules.sandbox.domain.events import SANDBOX_RUN_FINISHED
from app.modules.sandbox.models import SandboxRun, SandboxRunResult, SandboxValidation
from app.modules.sandbox.repository import SandboxRepository
from app.modules.sandbox.schemas import (
    DatasetRead,
    KpiComparison,
    RunCreate,
    RunSubmit,
    SandboxReportRead,
    SandboxRunRead,
    SandboxRunResultRead,
    SandboxValidationRead,
)

_MIN_UNITS = {"ms", "latency", "time", "%"}


class SandboxService:
    def __init__(self, session: AsyncSession, outbox: Outbox, user: User) -> None:
        self.session = session
        self.outbox = outbox
        self.user = user
        self.repo = SandboxRepository(session)

    async def list_datasets(self) -> list[DatasetRead]:
        datasets = await self.repo.list_datasets()
        return [DatasetRead.model_validate(d) for d in datasets]

    async def _compose_run(self, run: SandboxRun) -> SandboxRunRead:
        return SandboxRunRead(
            id=run.id,
            pilot_id=run.pilot_id,
            milestone_id=run.milestone_id,
            dataset_id=run.dataset_id,
            performer_profile_id=run.performer_profile_id,
            endpoint_url=run.endpoint_url,
            status=run.status,
            started_at=run.started_at,
            finished_at=run.finished_at,
            result=SandboxRunResultRead.model_validate(run.result) if run.result else None,
            validation=SandboxValidationRead.model_validate(run.validation)
            if run.validation
            else None,
            created_at=run.created_at,
        )

    async def start_run(self, pilot_id: uuid.UUID, payload: RunCreate) -> SandboxRunRead:
        pilot = await self.session.get(Pilot, pilot_id)
        if pilot is None:
            raise NotFoundError("Пилот не найден")
        dataset = await self.repo.get_dataset(payload.dataset_id)
        if dataset is None:
            raise NotFoundError("Датасет не найден")

        run = await self.repo.create_run(
            SandboxRun(
                pilot_id=pilot.id,
                milestone_id=payload.milestone_id,
                dataset_id=dataset.id,
                performer_profile_id=pilot.performer_profile_id,
                status="pending",
                started_at=datetime.now(UTC),
            )
        )
        pilot.status = "in_sandbox"
        if payload.milestone_id:
            milestone = await self.session.get(Milestone, payload.milestone_id)
            if milestone and milestone.status == "pending":
                milestone.status = "active"
        await self.session.commit()
        return await self._compose_run(run)

    async def get_run(self, run_id: uuid.UUID) -> SandboxRunRead:
        run = await self.repo.get_run(run_id)
        if run is None:
            raise NotFoundError("Прогон не найден")
        return await self._compose_run(run)

    async def submit_result(self, run_id: uuid.UUID, payload: RunSubmit) -> SandboxRunRead:
        run = await self.repo.get_run(run_id)
        if run is None:
            raise NotFoundError("Прогон не найден")
        if run.status == "succeeded":
            return await self._compose_run(run)

        if payload.endpoint_url:
            run.endpoint_url = payload.endpoint_url

        dataset = await self.repo.get_dataset(run.dataset_id)
        milestone = (
            await self.session.get(Milestone, run.milestone_id) if run.milestone_id else None
        )
        plan = (
            milestone.target_kpis
            if milestone and milestone.target_kpis
            else dataset.metrics_spec.get("kpis", [])
            if dataset
            else []
        )

        metrics, accuracy, latency = self._compute_metrics(plan, run.id, payload.result)
        validation_status, errors = self._validate(
            payload.result, dataset.schema if dataset else {}
        )

        await self.repo.create_validation(
            SandboxValidation(
                run_id=run.id,
                status=validation_status,
                errors=errors,
                schema_snapshot=dataset.schema if dataset else {},
            )
        )
        await self.repo.create_result(
            SandboxRunResult(
                run_id=run.id,
                metrics=metrics,
                accuracy=accuracy,
                latency_ms=latency,
                report={"plan": plan, "fact": metrics, "endpoint_url": run.endpoint_url},
            )
        )

        run.status = "succeeded"
        run.finished_at = datetime.now(UTC)
        if milestone and milestone.status == "active":
            milestone.status = "kpi_submitted"
        pilot = await self.session.get(Pilot, run.pilot_id)
        if pilot:
            pilot.status = "kpi_review"

        passed = all(m["passed"] for m in metrics)
        self.outbox.record(
            Event(
                type=SANDBOX_RUN_FINISHED,
                aggregate_type="sandbox_run",
                aggregate_id=run.id,
                actor_user_id=self.user.id,
                payload={"run_id": str(run.id), "pilot_id": str(run.pilot_id), "passed": passed},
            )
        )
        await self.session.commit()
        await self.outbox.dispatch()
        return await self._compose_run(run)

    async def get_validation(self, run_id: uuid.UUID) -> SandboxValidationRead:
        run = await self.repo.get_run(run_id)
        if run is None:
            raise NotFoundError("Прогон не найден")
        if run.validation is None:
            raise NotFoundError("Валидация ещё не выполнена")
        return SandboxValidationRead.model_validate(run.validation)

    async def get_report(self, run_id: uuid.UUID) -> SandboxReportRead:
        run = await self.repo.get_run(run_id)
        if run is None:
            raise NotFoundError("Прогон не найден")
        if run.result is None:
            raise NotFoundError("Отчёт ещё не сформирован")
        plan_vs_fact = [
            KpiComparison(
                code=m["code"],
                name=m.get("name", m["code"]),
                plan=float(m.get("plan", 0)),
                fact=float(m.get("fact", 0)),
                unit=m.get("unit", ""),
                passed=bool(m.get("passed", False)),
            )
            for m in run.result.metrics
        ]
        return SandboxReportRead(
            run_id=run.id,
            dataset_id=run.dataset_id,
            status=run.status,
            accuracy=float(run.result.accuracy),
            latency_ms=run.result.latency_ms,
            plan_vs_fact=plan_vs_fact,
            report=run.result.report,
        )

    def _compute_metrics(
        self, plan: list, run_id: uuid.UUID, submitted: dict | None
    ) -> tuple[list, float, int]:
        seed = zlib.crc32(run_id.bytes)
        submitted_metrics: dict[str, float] = {}
        if submitted and isinstance(submitted.get("metrics"), list):
            for item in submitted["metrics"]:
                if isinstance(item, dict) and "code" in item:
                    submitted_metrics[str(item["code"])] = float(item.get("fact", 0))

        metrics: list[dict] = []
        for kpi in plan:
            code = kpi.get("code", "")
            name = kpi.get("name", code)
            unit = kpi.get("unit", "")
            target = float(kpi.get("target", 0))

            if code in submitted_metrics:
                fact = submitted_metrics[code]
            elif unit in _MIN_UNITS:
                fact = round(target * (0.8 + (seed % 20) / 100.0), 1)
            else:
                fact = round(target * (0.9 + (seed % 15) / 100.0), 3)
            passed = fact <= target if unit in _MIN_UNITS else fact >= target
            metrics.append(
                {
                    "code": code,
                    "name": name,
                    "plan": target,
                    "fact": fact,
                    "unit": unit,
                    "passed": passed,
                }
            )

        if not metrics:
            metrics = [
                {
                    "code": "f1",
                    "name": "Точность",
                    "plan": 0.9,
                    "fact": 0.87,
                    "unit": "f1",
                    "passed": False,
                }
            ]

        accuracy_values = [
            m["fact"]
            for m in metrics
            if m["code"] in ("f1", "accuracy") and m["unit"] not in _MIN_UNITS
        ]
        if not accuracy_values:
            accuracy_values = [m["fact"] for m in metrics if m["unit"] not in _MIN_UNITS]
        accuracy = round(sum(accuracy_values) / len(accuracy_values), 4) if accuracy_values else 0.9

        latency_values = [int(m["fact"]) for m in metrics if m["code"] == "latency"]
        latency = latency_values[0] if latency_values else 300 + (seed % 300)
        return metrics, accuracy, latency

    def _validate(self, result: dict | None, schema: dict) -> tuple[str, list]:
        if result is None:
            return "passed", []  # endpoint_url simulation
        if not isinstance(result, dict):
            return "failed", ["Результат должен быть объектом JSON"]
        required = schema.get("required", [])
        errors = [f"Отсутствует поле {field}" for field in required if field not in result]
        if "metrics" in result and not isinstance(result["metrics"], list):
            errors.append("Поле metrics должно быть списком")
        return ("failed", errors) if errors else ("passed", [])


def get_sandbox_service(
    session: AsyncSession = Depends(get_session),
    outbox: Outbox = Depends(get_outbox),
    user: User = Depends(get_current_user),
) -> SandboxService:
    return SandboxService(session=session, outbox=outbox, user=user)
