from app.modules.learning.domain.ports import LearningCardData


class StubLearningRecommender:
    """Returns 2-3 relevant cards by stage + industry, filling with universal cards."""

    async def recommend(
        self, cards: list[LearningCardData], stage: str, industry: str, limit: int = 3
    ) -> list[LearningCardData]:
        def score(card: LearningCardData) -> tuple[int, int]:
            industry_match = 1 if card.industry == industry else 0
            stage_match = 1 if card.stage == stage else 0
            universal = 1 if card.industry is None else 0
            return (stage_match, industry_match + universal)

        ordered = sorted(cards, key=score, reverse=True)
        return ordered[:limit]
