import uuid
from datetime import UTC, datetime

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.di import make_matching_engine, make_reputation
from app.core.errors import NotFoundError, PermissionDeniedError
from app.core.models import (
    MentorMenteeLink,
    Organization,
    OrganizationMember,
    PerformerProfile,
    User,
)
from app.core.outbox import Outbox
from app.core.security import get_current_user
from app.db.session import get_outbox, get_session
from app.modules.diagnostic.models import Lead
from app.modules.matching.domain.ports import (
    MatchingCandidateInput,
    MatchingEnginePort,
    ReputationPort,
)
from app.modules.matching.models import (
    Matching,
    MatchingCandidate,
    PortfolioCase,
    ProfileCalibration,
    Proposal,
)
from app.modules.matching.repository import MatchingRepository
from app.modules.matching.schemas import (
    CalibrationRead,
    MatchingCandidateRead,
    MatchingRead,
    PortfolioCaseRead,
    ProposalCreate,
    ProposalRead,
    TeamMember,
)


class MatchingService:
    def __init__(
        self,
        session: AsyncSession,
        outbox: Outbox,
        engine: MatchingEnginePort,
        reputation: ReputationPort,
        user: User,
    ) -> None:
        self.session = session
        self.outbox = outbox
        self.engine = engine
        self.reputation = reputation
        self.user = user
        self.repo = MatchingRepository(session)

    async def _resolve_performer_profile(self) -> PerformerProfile | None:
        result = await self.session.execute(
            select(PerformerProfile)
            .join(
                OrganizationMember,
                OrganizationMember.organization_id == PerformerProfile.organization_id,
            )
            .where(
                OrganizationMember.user_id == self.user.id, PerformerProfile.is_deleted.is_(False)
            )
        )
        return result.scalars().first()

    async def _resolve_mentor_mentee_link(self) -> MentorMenteeLink | None:
        result = await self.session.execute(
            select(MentorMenteeLink).where(
                (MentorMenteeLink.mentor_user_id == self.user.id)
                | (MentorMenteeLink.mentee_user_id == self.user.id),
                MentorMenteeLink.status == "active",
                MentorMenteeLink.is_deleted.is_(False),
            )
        )
        return result.scalars().first()

    async def _profile_by_org(self, organization_id: uuid.UUID) -> PerformerProfile | None:
        result = await self.session.execute(
            select(PerformerProfile).where(
                PerformerProfile.organization_id == organization_id,
                PerformerProfile.is_deleted.is_(False),
            )
        )
        return result.scalars().first()

    async def _org_has_link(self, organization_id: uuid.UUID) -> bool:
        result = await self.session.execute(
            select(MentorMenteeLink.id).where(
                MentorMenteeLink.organization_id == organization_id,
                MentorMenteeLink.status == "active",
                MentorMenteeLink.is_deleted.is_(False),
            )
        )
        return result.scalars().first() is not None

    async def _organization_name(self, organization_id: uuid.UUID | None) -> str | None:
        if organization_id is None:
            return None
        org = await self.session.get(Organization, organization_id)
        return org.name if org else None

    async def _user_name(self, user_id: uuid.UUID | None) -> str:
        if user_id is None:
            return ""
        user = await self.session.get(User, user_id)
        return user.full_name if user else ""

    async def _default_team(
        self, profile: PerformerProfile | None, link: MentorMenteeLink | None
    ) -> list[dict]:
        if link:
            mentor = await self.session.get(User, link.mentor_user_id)
            mentee = await self.session.get(User, link.mentee_user_id)
            return [
                {
                    "user_id": str(link.mentor_user_id),
                    "full_name": mentor.full_name if mentor else "",
                    "role": "mentor",
                },
                {
                    "user_id": str(link.mentee_user_id),
                    "full_name": mentee.full_name if mentee else "",
                    "role": "mentee",
                },
            ]
        return [
            {"user_id": str(self.user.id), "full_name": self.user.full_name, "role": "performer"}
        ]

    async def _compose_candidate(self, candidate: MatchingCandidate) -> MatchingCandidateRead:
        performer_name = None
        team: list[TeamMember] = []
        cases: list[PortfolioCaseRead] = []

        if candidate.performer_profile_id:
            profile = await self.session.get(PerformerProfile, candidate.performer_profile_id)
            if profile:
                performer_name = await self._organization_name(profile.organization_id)
                cases = [
                    PortfolioCaseRead.model_validate(c)
                    for c in await self.repo.list_cases(profile.id)
                ]

        if candidate.mentor_mentee_link_id:
            link = await self.session.get(MentorMenteeLink, candidate.mentor_mentee_link_id)
            if link:
                team = [
                    TeamMember(
                        user_id=link.mentor_user_id,
                        full_name=await self._user_name(link.mentor_user_id),
                        role="mentor",
                    ),
                    TeamMember(
                        user_id=link.mentee_user_id,
                        full_name=await self._user_name(link.mentee_user_id),
                        role="mentee",
                    ),
                ]
                if performer_name is None and link.organization_id:
                    performer_name = await self._organization_name(link.organization_id)

        return MatchingCandidateRead(
            id=candidate.id,
            performer_profile_id=candidate.performer_profile_id,
            mentor_mentee_link_id=candidate.mentor_mentee_link_id,
            score=float(candidate.score),
            rationale=candidate.rationale,
            meta=candidate.meta,
            rank=candidate.rank,
            performer_name=performer_name,
            team=team,
            cases=cases,
        )

    async def generate_matching(self, lead_id: uuid.UUID) -> MatchingRead:
        lead = await self.session.get(Lead, lead_id)
        if lead is None:
            raise NotFoundError("Заявка не найдена")

        profiles = list(
            (
                await self.session.execute(
                    select(PerformerProfile).where(PerformerProfile.is_deleted.is_(False))
                )
            ).scalars()
        )
        links = list(
            (
                await self.session.execute(
                    select(MentorMenteeLink).where(
                        MentorMenteeLink.status == "active", MentorMenteeLink.is_deleted.is_(False)
                    )
                )
            ).scalars()
        )

        inputs: list[MatchingCandidateInput] = []
        for profile in profiles:
            inputs.append(
                MatchingCandidateInput(
                    performer_profile_id=profile.id,
                    mentor_mentee_link_id=None,
                    capabilities=profile.capabilities,
                    verified=profile.verified,
                    verified_cases=await self.repo.count_cases(profile.id),
                    mentor_mentee_available=await self._org_has_link(profile.organization_id),
                )
            )
        for link in links:
            profile = (
                await self._profile_by_org(link.organization_id) if link.organization_id else None
            )
            inputs.append(
                MatchingCandidateInput(
                    performer_profile_id=profile.id if profile else None,
                    mentor_mentee_link_id=link.id,
                    capabilities=profile.capabilities if profile else {},
                    verified=profile.verified if profile else False,
                    verified_cases=await self.repo.count_cases(profile.id) if profile else 0,
                    mentor_mentee_available=True,
                )
            )

        ranked = await self.engine.rank(lead.industry, float(lead.budget), inputs)
        matching = await self.repo.create_matching(
            Matching(lead_id=lead.id, status="active", generated_at=datetime.now(UTC))
        )
        for index, item in enumerate(ranked):
            await self.repo.add_candidate(
                MatchingCandidate(
                    matching_id=matching.id,
                    performer_profile_id=item.performer_profile_id,
                    mentor_mentee_link_id=item.mentor_mentee_link_id,
                    score=item.score,
                    rationale=item.rationale,
                    meta=item.meta,
                    rank=index + 1,
                )
            )
        await self.session.commit()
        return await self.get_matching(matching.id)

    async def get_matching(self, matching_id: uuid.UUID) -> MatchingRead:
        matching = await self.repo.get_matching(matching_id)
        if matching is None:
            raise NotFoundError("Подборка не найдена")
        candidates = [await self._compose_candidate(c) for c in matching.candidates]
        return MatchingRead(
            id=matching.id,
            lead_id=matching.lead_id,
            status=matching.status,
            generated_at=matching.generated_at,
            candidates=candidates,
        )

    async def submit_proposal(self, lead_id: uuid.UUID, payload: ProposalCreate) -> ProposalRead:
        lead = await self.session.get(Lead, lead_id)
        if lead is None:
            raise NotFoundError("Заявка не найдена")

        profile = await self._resolve_performer_profile()
        link = await self._resolve_mentor_mentee_link()
        if profile is None and link is None:
            raise PermissionDeniedError("Нет профиля исполнителя или связки Наставник+Стажёр")

        team = payload.team_composition or await self._default_team(profile, link)
        proposal = await self.repo.create_proposal(
            Proposal(
                lead_id=lead.id,
                owner_user_id=self.user.id,
                performer_profile_id=profile.id if profile else None,
                mentor_mentee_link_id=link.id if link else None,
                team_composition=team,
                curator_role=payload.curator_role,
                review_terms=payload.review_terms or {},
                cover_letter=payload.cover_letter,
                status="submitted",
            )
        )
        await self.session.commit()
        return ProposalRead.model_validate(proposal)

    async def list_proposals(self) -> list[ProposalRead]:
        proposals = await self.repo.list_proposals(self.user.id)
        return [ProposalRead.model_validate(p) for p in proposals]

    async def withdraw_proposal(self, proposal_id: uuid.UUID) -> ProposalRead:
        proposal = await self.repo.get_proposal(proposal_id)
        if proposal is None:
            raise NotFoundError("Отклик не найден")
        if proposal.owner_user_id != self.user.id:
            raise PermissionDeniedError("Нет доступа к отклику")
        if proposal.status == "withdrawn":
            return ProposalRead.model_validate(proposal)
        proposal.status = "withdrawn"
        await self.session.commit()
        return ProposalRead.model_validate(proposal)

    async def list_portfolio(self) -> list[PortfolioCaseRead]:
        profile = await self._resolve_performer_profile()
        cases: dict[uuid.UUID, PortfolioCase] = {}
        if profile:
            for case in await self.repo.list_cases(profile.id):
                cases[case.id] = case
        result = await self.session.execute(
            select(PortfolioCase).where(
                (PortfolioCase.mentee_user_id == self.user.id)
                | (PortfolioCase.mentor_user_id == self.user.id),
                PortfolioCase.is_deleted.is_(False),
            )
        )
        for case in result.scalars():
            cases[case.id] = case
        ordered = sorted(cases.values(), key=lambda c: c.confirmed_at or c.created_at, reverse=True)
        return [PortfolioCaseRead.model_validate(c) for c in ordered]

    async def get_portfolio(self, case_id: uuid.UUID) -> PortfolioCaseRead:
        case = await self.session.get(PortfolioCase, case_id)
        if case is None:
            raise NotFoundError("Кейс не найден")
        return PortfolioCaseRead.model_validate(case)

    async def calibrate(self) -> CalibrationRead:
        profile = await self._resolve_performer_profile()
        if profile is None:
            raise PermissionDeniedError("Нет профиля исполнителя")
        cases = await self.repo.count_cases(profile.id)
        result = await self.reputation.calibrate(cases, profile.capabilities)
        profile.verified = bool(result["verified"])
        calibration = await self.repo.create_calibration(
            ProfileCalibration(
                performer_profile_id=profile.id, kind="reputation", result=result, status="approved"
            )
        )
        await self.session.commit()
        return CalibrationRead.model_validate(calibration)


def get_matching_service(
    session: AsyncSession = Depends(get_session),
    outbox: Outbox = Depends(get_outbox),
    user: User = Depends(get_current_user),
) -> MatchingService:
    return MatchingService(
        session=session,
        outbox=outbox,
        engine=make_matching_engine(),
        reputation=make_reputation(),
        user=user,
    )
