from app.modules.matching.domain.ports import (
    MatchingCandidateInput,
    RankedCandidate,
)


class RuleBasedMatching:
    """Deterministic rule-based scoring.

    Weights: industry, verified cases, mentor+mentee format, verification.
    """

    async def rank(
        self,
        lead_industry: str,
        lead_budget: float,
        candidates: list[MatchingCandidateInput],
    ) -> list[RankedCandidate]:
        ranked: list[RankedCandidate] = []
        for c in candidates:
            industries = c.capabilities.get("industries", [])
            industry_match = lead_industry in industries
            case_score = min(c.verified_cases, 3) / 3.0
            rules = {
                "industry": 0.4 if industry_match else 0.0,
                "cases": 0.3 * case_score,
                "mentor_mentee": 0.2 if c.mentor_mentee_available else 0.0,
                "verified": 0.1 if c.verified else 0.0,
            }
            score = round(sum(rules.values()), 3)
            rationale_parts = []
            if industry_match:
                rationale_parts.append(f"совпадение отрасли «{lead_industry}»")
            if c.verified_cases:
                rationale_parts.append(f"{c.verified_cases} подтверждённых кейсов")
            if c.mentor_mentee_available:
                rationale_parts.append("доступен формат Наставник + Стажёр")
            if c.verified:
                rationale_parts.append("верифицированный профиль")
            rationale = (
                "; ".join(rationale_parts) if rationale_parts else "нет релевантных сигналов"
            )
            ranked.append(
                RankedCandidate(
                    performer_profile_id=c.performer_profile_id,
                    mentor_mentee_link_id=c.mentor_mentee_link_id,
                    score=score,
                    rationale=rationale,
                    meta={
                        "matched_industries": industries if industry_match else [],
                        "budget_ok": True,
                        "verified_cases": c.verified_cases,
                        "mentor_mentee_available": c.mentor_mentee_available,
                        "rule_scores": rules,
                    },
                )
            )
        ranked.sort(key=lambda r: r.score, reverse=True)
        return ranked


class StubReputation:
    async def calibrate(self, profile_cases: int, capabilities: dict) -> dict:
        verified = profile_cases >= 1
        return {
            "verified": verified,
            "cases": profile_cases,
            "checks": [
                {
                    "name": "case",
                    "passed": profile_cases >= 1,
                    "detail": f"подтверждённых кейсов: {profile_cases}",
                },
                {
                    "name": "capability",
                    "passed": bool(capabilities.get("industries")),
                    "detail": "заполнены отрасли",
                },
            ],
        }
