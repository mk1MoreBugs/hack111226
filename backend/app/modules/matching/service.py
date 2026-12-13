import json
import uuid
from datetime import UTC, datetime

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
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
from app.core.serialization import sha256_hex, stable_json
from app.db.session import get_outbox, get_session
from app.modules.diagnostic.models import Lead
from app.modules.matching.domain.ports import (
    DEFAULT_DATASET_VERSION,
    CandidateProfile,
    CaseRef,
    LeadProfile,
    MatchingEnginePort,
    ReputationPort,
    lead_snapshot_hash,
)
from app.modules.matching.infra.llm.explain import explain_source_token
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
    ComponentContributionRead,
    MatchingCandidateRead,
    MatchingGenerateRequest,
    MatchingRead,
    PortfolioCaseRead,
    ProposalCreate,
    ProposalRead,
    RejectedCandidateRead,
    TeamMember,
)


def _to_plain(value: object) -> object:
    return json.loads(stable_json(value))


def _public_meta(meta: dict) -> dict:
    return {key: value for key, value in meta.items() if not key.startswith("_")}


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

    @staticmethod
    def _llm_ready(enabled: bool) -> bool:
        """Флаг сам по себе ничего не даёт: без ключа движок остаётся детерминированным.

        От этого зависит lead_snapshot_hash, иначе после появления ключа API вернул бы
        ранее сохранённый шаблонный прогон из кэша идемпотентности.
        """
        return bool(enabled and settings.giga_api_key)

    @staticmethod
    def _explain_source_token() -> str:
        """Совпадает с engine._explain_source: шаблон, либо ``llm:<модель>:<промпт>``."""
        return explain_source_token(
            settings.giga_model,
            MatchingService._llm_ready(settings.matching_llm_explain),
        )

    # -- matching -----------------------------------------------------------

    async def generate_matching(
        self, lead_id: uuid.UUID, payload: MatchingGenerateRequest
    ) -> MatchingRead:
        lead = await self.session.get(Lead, lead_id)
        if lead is None:
            raise NotFoundError("Заявка не найдена")
        if lead.customer_user_id != self.user.id:
            raise PermissionDeniedError("Нет доступа к этой заявке")

        lead_profile = self._to_lead_profile(lead)
        snapshot_hash = lead_snapshot_hash(
            lead_profile,
            DEFAULT_DATASET_VERSION,
            payload.weights_profile,
            self._explain_source_token(),
        )

        if not payload.force:
            existing = await self.repo.find_active_matching(lead.id, snapshot_hash)
            if existing is not None:
                return await self._compose_matching(existing)

        candidates = await self._load_candidates()

        result = await self.engine.rank(
            lead_profile,
            candidates,
            top_n=5,
            weights_profile=payload.weights_profile,
        )

        matching = await self.repo.create_matching(
            Matching(
                lead_id=lead.id,
                status="active",
                generated_at=datetime.now(UTC),
                lead_snapshot_hash=snapshot_hash,
                dataset_version=DEFAULT_DATASET_VERSION,
                algorithm_version=result.run.algorithm_version,
                weights_profile=result.run.weights_profile,
                run=_to_plain(result.run),
                rejected=_to_plain(result.rejected),
            )
        )
        for item in result.candidates:
            await self.repo.add_candidate(
                MatchingCandidate(
                    matching_id=matching.id,
                    performer_profile_id=item.performer_profile_id,
                    mentor_mentee_link_id=item.mentor_mentee_link_id,
                    score=item.score,
                    fit=item.fit,
                    band=item.band,
                    confidence=item.confidence,
                    rationale=item.rationale,
                    components=_to_plain(item.components),
                    warnings=item.warnings,
                    pros=item.pros,
                    cons=item.cons,
                    counterfactuals=item.counterfactuals,
                    tags=item.tags,
                    evidence_case_ids=item.evidence_case_ids,
                    meta=_public_meta(item.meta),
                    rank=item.rank,
                )
            )

        for previous in await self.repo.list_active_matchings(lead.id):
            if previous.id != matching.id:
                previous.status = "superseded"

        if lead.status == "published":
            lead.status = "matching"

        await self.session.commit()
        return await self._compose_matching(matching)

    async def get_matching(self, matching_id: uuid.UUID) -> MatchingRead:
        matching = await self.repo.get_matching(matching_id)
        if matching is None:
            raise NotFoundError("Подборка не найдена")
        lead = await self.session.get(Lead, matching.lead_id)
        if lead is None or lead.customer_user_id != self.user.id:
            raise PermissionDeniedError("Нет доступа к подборке")
        return await self._compose_matching(matching)

    # -- candidate assembly -------------------------------------------------

    async def _load_candidates(self) -> list[CandidateProfile]:
        profiles = await self.repo.list_profiles()
        links = await self.repo.list_active_links()
        all_cases = await self.repo.list_cases_by_profiles([profile.id for profile in profiles])

        cases_by_profile: dict[uuid.UUID, list[PortfolioCase]] = {}
        for case in all_cases:
            cases_by_profile.setdefault(case.performer_profile_id, []).append(case)

        profile_by_org = {profile.organization_id: profile for profile in profiles}
        org_names: dict[uuid.UUID, str] = {}
        candidates: list[CandidateProfile] = []

        for profile in profiles:
            name = await self._organization_name(profile.organization_id, org_names)
            candidates.append(
                self._to_candidate_profile(
                    profile, cases_by_profile.get(profile.id, []), None, name
                )
            )

        for link in links:
            profile = profile_by_org.get(link.organization_id) if link.organization_id else None
            name = (
                await self._organization_name(link.organization_id, org_names)
                if link.organization_id
                else "Наставник + Стажёр"
            )
            cases = cases_by_profile.get(profile.id, []) if profile else []
            candidates.append(self._to_candidate_profile(profile, cases, link, name))

        return candidates

    def _to_lead_profile(self, lead: Lead) -> LeadProfile:
        return LeadProfile(
            lead_id=lead.id,
            title=lead.title,
            industry=lead.industry,
            pain=lead.pain,
            budget=float(lead.budget),
            constraints=lead.constraints or {},
            baseline=lead.baseline or {},
            target_kpis=lead.target_kpis or [],
            diagnostic_profile=lead.diagnostic_profile or {},
            customer_org_name=None,
            extraction_source="llm" if self._llm_ready(settings.matching_llm_extract) else "rules",
        )

    def _to_candidate_profile(
        self,
        profile: PerformerProfile | None,
        cases: list[PortfolioCase],
        link: MentorMenteeLink | None,
        name: str,
    ) -> CandidateProfile:
        capabilities = dict((profile.capabilities or {}) if profile else {})
        return CandidateProfile(
            performer_profile_id=profile.id if profile else None,
            mentor_mentee_link_id=link.id if link else None,
            name=name,
            capabilities=capabilities,
            cases=[self._to_case_ref(case) for case in cases],
            verified=bool(profile.verified) if profile else False,
            search_text=str(capabilities.get("search_text") or ""),
            capabilities_digest=sha256_hex(stable_json(capabilities)),
        )

    @staticmethod
    def _to_case_ref(case: PortfolioCase) -> CaseRef:
        finished_at = case.finished_at or case.confirmed_at
        cost = case.implementation_cost_rub
        return CaseRef(
            id=case.id,
            industry=case.industry,
            task=case.task,
            metrics=list(case.metrics or []),
            plan_kpis=list(case.plan_kpis or []),
            actual_kpis=list(case.actual_kpis or []),
            delivered_systems=list(case.delivered_systems or []),
            implementation_cost_rub=float(cost) if cost is not None else None,
            duration_days=case.duration_days,
            finished_at=finished_at.isoformat() if finished_at else None,
            is_synthetic=case.real_verification_status == "not_verified",
            real_verification_status=case.real_verification_status or "",
        )

    # -- read composition ---------------------------------------------------

    async def _compose_matching(self, matching: Matching) -> MatchingRead:
        candidates = [await self._compose_candidate(candidate) for candidate in matching.candidates]
        rejected = [
            RejectedCandidateRead.model_validate(item) for item in (matching.rejected or [])
        ]
        return MatchingRead(
            id=matching.id,
            lead_id=matching.lead_id,
            status=matching.status,
            generated_at=matching.generated_at,
            lead_snapshot_hash=matching.lead_snapshot_hash,
            dataset_version=matching.dataset_version,
            algorithm_version=matching.algorithm_version,
            weights_profile=matching.weights_profile,
            run=matching.run or {},
            rejected=rejected,
            candidates=candidates,
        )

    async def _compose_candidate(self, candidate: MatchingCandidate) -> MatchingCandidateRead:
        performer_name = None
        team: list[TeamMember] = []
        cases: list[PortfolioCaseRead] = []

        if candidate.performer_profile_id:
            profile = await self.session.get(PerformerProfile, candidate.performer_profile_id)
            if profile:
                performer_name = await self._organization_name(profile.organization_id)
                cases = [
                    PortfolioCaseRead.model_validate(case)
                    for case in await self.repo.list_cases(profile.id)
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
            fit=candidate.fit,
            band=candidate.band,
            confidence=float(candidate.confidence),
            rationale=candidate.rationale,
            components=[
                ComponentContributionRead.model_validate(item)
                for item in (candidate.components or [])
            ],
            warnings=list(candidate.warnings or []),
            pros=list(candidate.pros or []),
            cons=list(candidate.cons or []),
            counterfactuals=list(candidate.counterfactuals or []),
            tags=list(candidate.tags or []),
            evidence_case_ids=list(candidate.evidence_case_ids or []),
            meta=candidate.meta or {},
            rank=candidate.rank,
            performer_name=performer_name,
            team=team,
            cases=cases,
        )

    # -- performer / proposal helpers (unchanged behaviour) -----------------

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

    async def _organization_name(
        self, organization_id: uuid.UUID | None, cache: dict[uuid.UUID, str] | None = None
    ) -> str | None:
        if organization_id is None:
            return None
        if cache is not None and organization_id in cache:
            return cache[organization_id]
        org = await self.session.get(Organization, organization_id)
        name = org.name if org else None
        if cache is not None:
            cache[organization_id] = name or ""
        return name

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
        return [ProposalRead.model_validate(proposal) for proposal in proposals]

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
        ordered = sorted(
            cases.values(), key=lambda case: case.confirmed_at or case.created_at, reverse=True
        )
        return [PortfolioCaseRead.model_validate(case) for case in ordered]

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
