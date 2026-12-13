import uuid
from decimal import Decimal

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.di import make_diagnostic_agent, make_diagnostic_summarizer
from app.core.errors import ConflictError, NotFoundError, PermissionDeniedError
from app.core.events import Event
from app.core.models import OrganizationMember, User
from app.core.outbox import Outbox
from app.core.security import get_current_user
from app.db.session import get_outbox, get_session
from app.modules.diagnostic.domain.events import DIAGNOSTIC_COMPLETED, LEAD_PUBLISHED
from app.modules.diagnostic.domain.ports import (
    DiagnosticAgentPort,
    DiagnosticBrief,
    DiagnosticSummaryPort,
    Message,
)
from app.modules.diagnostic.models import DiagnosticMessage, DiagnosticSession, Lead
from app.modules.diagnostic.repository import DiagnosticRepository
from app.modules.diagnostic.schemas import (
    DiagnosticSessionListItem,
    DiagnosticSessionRead,
    DiagnosticSummaryRead,
    DiagnosticSummaryRequest,
    KpiRead,
    LeadCreate,
    LeadRead,
    LeadUpdate,
    MessageRead,
    TechnologyRead,
)


class DiagnosticService:
    def __init__(
        self,
        session: AsyncSession,
        outbox: Outbox,
        agent: DiagnosticAgentPort,
        user: User,
    ) -> None:
        self.session = session
        self.outbox = outbox
        self.agent = agent
        self.user = user
        self.repo = DiagnosticRepository(session)

    async def _organization_id(self) -> uuid.UUID:
        result = await self.session.execute(
            select(OrganizationMember).where(OrganizationMember.user_id == self.user.id)
        )
        member = result.scalars().first()
        if member is None:
            raise PermissionDeniedError("Пользователь не привязан к организации")
        return member.organization_id

    async def _history(self, session_id: uuid.UUID) -> list[Message]:
        messages = await self.repo.list_messages(session_id)
        return [
            Message(sender=m.sender, content=m.content, created_at=m.created_at)
            for m in messages
        ]

    async def _lead_by_session(self, session_id: uuid.UUID) -> Lead | None:
        return await self.repo.get_lead_by_session(session_id)

    async def _session_read(self, session: DiagnosticSession) -> DiagnosticSessionRead:
        history = await self._history(session.id)
        next_question = None
        if session.status == "in_progress":
            next_question = self.agent.next_question(history)
        lead = await self._lead_by_session(session.id)
        return DiagnosticSessionRead(
            id=session.id,
            status=session.status,
            messages=[
                MessageRead(sender=m.sender, content=m.content, created_at=m.created_at)
                for m in history
            ],
            next_question=next_question,
            lead=LeadRead.model_validate(lead) if lead else None,
            created_at=session.created_at,
        )

    async def _session_item(self, session: DiagnosticSession) -> DiagnosticSessionListItem:
        lead = await self._lead_by_session(session.id)
        return DiagnosticSessionListItem(
            id=session.id,
            status=session.status,
            lead=LeadRead.model_validate(lead) if lead else None,
            created_at=session.created_at,
        )

    async def _get_owned_session(self, session_id: uuid.UUID) -> DiagnosticSession:
        session = await self.repo.get_session(session_id)
        if session is None:
            raise NotFoundError("Диагностика не найдена")
        if session.customer_user_id != self.user.id:
            raise PermissionDeniedError("Нет доступа к этой диагностике")
        return session

    async def start(self) -> DiagnosticSessionRead:
        organization_id = await self._organization_id()
        diagnostic = DiagnosticSession(
            customer_user_id=self.user.id,
            organization_id=organization_id,
            status="in_progress",
        )
        await self.repo.add_session(diagnostic)
        await self.repo.add_message(
            DiagnosticMessage(
                diagnostic_session_id=diagnostic.id,
                sender="agent",
                content=self.agent.opening_question(),
            )
        )
        await self.session.commit()
        return await self._session_read(diagnostic)

    async def list_sessions(self) -> list[DiagnosticSessionListItem]:
        result = await self.session.execute(
            select(DiagnosticSession)
            .where(
                DiagnosticSession.customer_user_id == self.user.id,
                DiagnosticSession.is_deleted.is_(False),
            )
            .order_by(DiagnosticSession.created_at.desc())
        )
        sessions = list(result.scalars())
        return [await self._session_item(s) for s in sessions]

    async def get_session(self, session_id: uuid.UUID) -> DiagnosticSessionRead:
        session = await self._get_owned_session(session_id)
        return await self._session_read(session)

    async def answer(self, session_id: uuid.UUID, content: str) -> DiagnosticSessionRead:
        session = await self._get_owned_session(session_id)
        if session.status == "converted":
            raise ConflictError("Диагностика уже преобразована в ТЗ")
        await self.repo.add_message(
            DiagnosticMessage(diagnostic_session_id=session.id, sender="customer", content=content)
        )
        history = await self._history(session.id)
        next_question = self.agent.next_question(history)
        if next_question:
            await self.repo.add_message(
                DiagnosticMessage(
                    diagnostic_session_id=session.id, sender="agent", content=next_question
                )
            )
        else:
            session.status = "completed"
        await self.session.commit()
        return await self._session_read(await self.repo.get_session(session_id))

    async def complete(self, session_id: uuid.UUID) -> LeadRead:
        session = await self._get_owned_session(session_id)
        history = await self._history(session.id)
        profile = await self.agent.generate_profile(history)

        lead = Lead(
            diagnostic_session_id=session.id,
            customer_organization_id=session.organization_id,
            customer_user_id=self.user.id,
            status="draft",
            title=f"Пилот: {profile.pain[:80] or 'новая задача'}",
            industry=profile.industry,
            pain=profile.pain,
            budget=profile.budget,
            constraints={
                **profile.constraints,
                "budget": {"min": profile.budget * 0.5, "max": profile.budget},
            },
            baseline={
                "process": profile.pain,
                "current": profile.baseline,
                "expected_effect": profile.expected_effect,
            },
            target_kpis=profile.target_kpis,
            diagnostic_profile={
                "role": profile.role,
                "goal": profile.goal,
                "industry": profile.industry,
                "pain": profile.pain,
                "baseline": profile.baseline,
                "data": profile.data,
                "constraints": profile.constraints,
                "technologies": profile.technologies,
                "draft_tz": profile.draft_tz,
                "expected_effect": profile.expected_effect,
                "agent_steps": profile.agent_steps,
            },
            generated_by="ai_stub",
        )
        await self.repo.create_lead(lead)
        session.status = "converted"
        self.outbox.record(
            Event(
                type=DIAGNOSTIC_COMPLETED,
                aggregate_type="lead",
                aggregate_id=lead.id,
                actor_user_id=self.user.id,
                payload={"lead_id": str(lead.id), "industry": lead.industry},
            )
        )
        await self.session.commit()
        await self.outbox.dispatch()
        return LeadRead.model_validate(lead)

    async def list_leads(self) -> list[LeadRead]:
        leads = await self.repo.list_leads(self.user.id)
        return [LeadRead.model_validate(lead) for lead in leads]

    async def create_lead(self, payload: LeadCreate) -> LeadRead:
        """Единый шлюз для фронтенда: сессия + диалог + заявка в одной транзакции."""
        organization_id = await self._organization_id()
        diagnostic = DiagnosticSession(
            customer_user_id=self.user.id,
            organization_id=organization_id,
            status="completed",
        )
        await self.repo.add_session(diagnostic)
        for message in payload.dialogue:
            await self.repo.add_message(
                DiagnosticMessage(
                    diagnostic_session_id=diagnostic.id,
                    sender="agent" if message.author == "bot" else "customer",
                    content=message.text,
                )
            )
        lead = Lead(
            diagnostic_session_id=diagnostic.id,
            customer_organization_id=organization_id,
            customer_user_id=self.user.id,
            status=payload.status,
            title=payload.title,
            industry=payload.industry,
            pain=payload.pain,
            budget=Decimal(str(payload.budget)),
            constraints=payload.constraints,
            baseline=payload.baseline,
            target_kpis=payload.target_kpis,
            diagnostic_profile=payload.diagnostic_profile,
            generated_by="ai_stub",
        )
        await self.repo.create_lead(lead)
        self.outbox.record(
            Event(
                type=DIAGNOSTIC_COMPLETED,
                aggregate_type="lead",
                aggregate_id=lead.id,
                actor_user_id=self.user.id,
                payload={"lead_id": str(lead.id), "industry": lead.industry},
            )
        )
        if payload.status == "published":
            self.outbox.record(
                Event(
                    type=LEAD_PUBLISHED,
                    aggregate_type="lead",
                    aggregate_id=lead.id,
                    actor_user_id=self.user.id,
                    payload={"lead_id": str(lead.id), "industry": lead.industry},
                )
            )
        await self.session.commit()
        await self.outbox.dispatch()
        return LeadRead.model_validate(lead)

    async def list_all_leads(self) -> list[LeadRead]:
        leads = await self.repo.list_all_leads()
        return [LeadRead.model_validate(lead) for lead in leads]

    async def list_active_leads(self) -> list[LeadRead]:
        leads = await self.repo.list_active_leads()
        return [LeadRead.model_validate(lead) for lead in leads]

    async def get_lead(self, lead_id: uuid.UUID) -> LeadRead:
        lead = await self.repo.get_lead(lead_id)
        if lead is None:
            raise NotFoundError("Заявка не найдена")
        return LeadRead.model_validate(lead)

    async def update_lead(self, lead_id: uuid.UUID, payload: LeadUpdate) -> LeadRead:
        lead = await self.repo.get_lead(lead_id)
        if lead is None:
            raise NotFoundError("Заявка не найдена")
        if lead.customer_user_id != self.user.id:
            raise PermissionDeniedError("Нет доступа к этой заявке")
        if lead.status != "draft":
            raise ConflictError("Менять можно только черновик заявки")
        changes = payload.model_dump(exclude_unset=True)
        draft_tz = changes.pop("draft_tz", None)
        if draft_tz is not None:
            lead.diagnostic_profile = {**(lead.diagnostic_profile or {}), "draft_tz": draft_tz}
        for field, value in changes.items():
            setattr(lead, field, value)
        await self.repo.update_lead(lead)
        await self.session.commit()
        return LeadRead.model_validate(lead)

    async def publish_lead(self, lead_id: uuid.UUID) -> LeadRead:
        lead = await self.repo.get_lead(lead_id)
        if lead is None:
            raise NotFoundError("Заявка не найдена")
        if lead.customer_user_id != self.user.id:
            raise PermissionDeniedError("Нет доступа к этой заявке")
        lead.status = "published"
        await self.repo.update_lead(lead)
        self.outbox.record(
            Event(
                type=LEAD_PUBLISHED,
                aggregate_type="lead",
                aggregate_id=lead.id,
                actor_user_id=self.user.id,
                payload={"lead_id": str(lead.id), "budget": float(lead.budget)},
            )
        )
        await self.session.commit()
        await self.outbox.dispatch()
        return LeadRead.model_validate(lead)


class DiagnosticSummaryService:
    """Суммаризация ответов диагностики: ТЗ, технологии, KPI и эффект четырьмя запросами.

    Запросы идут последовательно (шлюз Polza.ai не любит параллельные вызовы).
    Если LLM недоступна (нет ключа, не-2xx, невалидный ответ), поля приходят как
    `None` и фронтенд остаётся на детерминированной схеме — запрос не падает.
    """

    def __init__(self, summarizer: DiagnosticSummaryPort) -> None:
        self.summarizer = summarizer

    async def summarize(self, payload: DiagnosticSummaryRequest) -> DiagnosticSummaryRead:
        brief = DiagnosticBrief(
            role=payload.role,
            industry=payload.industry,
            goal=payload.goal,
            pain=payload.pain,
            baseline=payload.baseline,
            data=payload.data,
            constraints=payload.constraints,
            kpis=payload.kpis,
            extra=payload.extra,
        )
        draft_tz = await self.summarizer.draft_tz(brief)
        suggestions = await self.summarizer.recommend_technologies(brief)
        kpi_suggestions = await self.summarizer.recommend_kpis(brief)
        expected_effect = await self.summarizer.expected_effect(brief)
        technologies = (
            [
                TechnologyRead(code=f"llm_{index}", name=item.name, why=item.why)
                for index, item in enumerate(suggestions, start=1)
            ]
            if suggestions
            else None
        )
        target_kpis = (
            [
                KpiRead(
                    code=f"llm_kpi_{index}",
                    name=item.name,
                    target=item.target,
                    unit=item.unit,
                    weight=item.weight,
                )
                for index, item in enumerate(kpi_suggestions, start=1)
            ]
            if kpi_suggestions
            else None
        )
        return DiagnosticSummaryRead(
            source=(
                "llm"
                if draft_tz and technologies and target_kpis and expected_effect
                else "fallback"
            ),
            draft_tz=draft_tz,
            technologies=technologies,
            target_kpis=target_kpis,
            expected_effect=expected_effect,
        )


def get_diagnostic_service(
    session: AsyncSession = Depends(get_session),
    outbox: Outbox = Depends(get_outbox),
    user: User = Depends(get_current_user),
) -> DiagnosticService:
    return DiagnosticService(
        session=session, outbox=outbox, agent=make_diagnostic_agent(), user=user
    )


def get_diagnostic_summary_service(
    summarizer: DiagnosticSummaryPort = Depends(make_diagnostic_summarizer),
) -> DiagnosticSummaryService:
    return DiagnosticSummaryService(summarizer=summarizer)
