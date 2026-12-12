import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.models import MentorMenteeLink, PerformerProfile
from app.modules.matching.models import (
    Matching,
    MatchingCandidate,
    PortfolioCase,
    ProfileCalibration,
    Proposal,
)


class MatchingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -- matching -----------------------------------------------------------

    async def create_matching(self, matching: Matching) -> Matching:
        self.session.add(matching)
        await self.session.flush()
        return matching

    async def add_candidate(self, candidate: MatchingCandidate) -> MatchingCandidate:
        self.session.add(candidate)
        await self.session.flush()
        return candidate

    async def get_matching(self, matching_id: uuid.UUID) -> Matching | None:
        result = await self.session.execute(
            select(Matching)
            .options(selectinload(Matching.candidates))
            .where(Matching.id == matching_id, Matching.is_deleted.is_(False))
        )
        return result.scalar_one_or_none()

    async def find_active_matching(self, lead_id: uuid.UUID, snapshot_hash: str) -> Matching | None:
        result = await self.session.execute(
            select(Matching)
            .options(selectinload(Matching.candidates))
            .where(
                Matching.lead_id == lead_id,
                Matching.lead_snapshot_hash == snapshot_hash,
                Matching.status == "active",
                Matching.is_deleted.is_(False),
            )
            .order_by(Matching.created_at.desc())
        )
        return result.scalars().first()

    async def list_active_matchings(self, lead_id: uuid.UUID) -> list[Matching]:
        result = await self.session.execute(
            select(Matching).where(
                Matching.lead_id == lead_id,
                Matching.status == "active",
                Matching.is_deleted.is_(False),
            )
        )
        return list(result.scalars())

    # -- candidate sources --------------------------------------------------

    async def list_profiles(self) -> list[PerformerProfile]:
        result = await self.session.execute(
            select(PerformerProfile).where(PerformerProfile.is_deleted.is_(False))
        )
        return list(result.scalars())

    async def list_cases_by_profiles(self, profile_ids: list[uuid.UUID]) -> list[PortfolioCase]:
        if not profile_ids:
            return []
        result = await self.session.execute(
            select(PortfolioCase)
            .where(
                PortfolioCase.performer_profile_id.in_(profile_ids),
                PortfolioCase.is_deleted.is_(False),
            )
            .order_by(PortfolioCase.confirmed_at.desc())
        )
        return list(result.scalars())

    async def list_active_links(self) -> list[MentorMenteeLink]:
        result = await self.session.execute(
            select(MentorMenteeLink).where(
                MentorMenteeLink.status == "active", MentorMenteeLink.is_deleted.is_(False)
            )
        )
        return list(result.scalars())

    # -- portfolio ----------------------------------------------------------

    async def count_cases(self, profile_id: uuid.UUID) -> int:
        result = await self.session.execute(
            select(func.count())
            .select_from(PortfolioCase)
            .where(
                PortfolioCase.performer_profile_id == profile_id,
                PortfolioCase.is_deleted.is_(False),
            )
        )
        return int(result.scalar_one())

    async def list_cases(self, profile_id: uuid.UUID) -> list[PortfolioCase]:
        result = await self.session.execute(
            select(PortfolioCase)
            .where(
                PortfolioCase.performer_profile_id == profile_id,
                PortfolioCase.is_deleted.is_(False),
            )
            .order_by(PortfolioCase.confirmed_at.desc())
        )
        return list(result.scalars())

    # -- proposals ----------------------------------------------------------

    async def create_proposal(self, proposal: Proposal) -> Proposal:
        self.session.add(proposal)
        await self.session.flush()
        return proposal

    async def get_proposal(self, proposal_id: uuid.UUID) -> Proposal | None:
        return await self.session.get(Proposal, proposal_id)

    async def list_proposals(self, user_id: uuid.UUID) -> list[Proposal]:
        result = await self.session.execute(
            select(Proposal)
            .where(Proposal.owner_user_id == user_id, Proposal.is_deleted.is_(False))
            .order_by(Proposal.created_at.desc())
        )
        return list(result.scalars())

    # -- calibration --------------------------------------------------------

    async def create_calibration(self, calibration: ProfileCalibration) -> ProfileCalibration:
        self.session.add(calibration)
        await self.session.flush()
        return calibration

    async def list_portfolio(self, profile_id: uuid.UUID) -> list[PortfolioCase]:
        return await self.list_cases(profile_id)
