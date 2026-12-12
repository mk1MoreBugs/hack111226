"""Step 4: diversification (MMR) and the mentor+mentee slot."""

from __future__ import annotations

from app.modules.matching.domain.ports import RankedCandidate

_LAMBDA = 0.75
_MENTOR_SLOT_POSITION = 2  # 3rd position, 0-based


def diversity_signature(candidate: RankedCandidate) -> set[str]:
    """MMR similarity is a Jaccard over industry canon ∪ task type ∪ systems.

    The engine precomputes the signature and stores it in ``meta["_signature"]``
    so the diversifier stays independent of normalization internals.
    """
    return set(candidate.meta.get("_signature") or [])


def ranking_score(candidate: RankedCandidate) -> float:
    """Full-precision score used for ordering; rounded ``score`` is for display."""
    return float(candidate.meta.get("_raw_score", candidate.score))


def _signature_jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 0.0
    union = left | right
    if not union:
        return 0.0
    return len(left & right) / len(union)


class Diversifier:
    def diversify(self, ranked: list[RankedCandidate], top_n: int) -> list[RankedCandidate]:
        if not ranked:
            return []
        # ranked is already sorted by score desc with a deterministic tiebreaker.
        selected = self._mmr(ranked, top_n)
        selected = self._apply_mentor_slot(ranked, selected, top_n)
        return selected[:top_n]

    def _mmr(self, ranked: list[RankedCandidate], top_n: int) -> list[RankedCandidate]:
        if len(ranked) <= 1:
            return list(ranked)
        pool = list(ranked)
        signatures = {id(c): diversity_signature(c) for c in pool}
        selected: list[RankedCandidate] = []

        while pool and len(selected) < top_n:
            best = max(
                pool,
                key=lambda candidate: (
                    ranking_score(candidate)
                    - _LAMBDA
                    * max(
                        (
                            _signature_jaccard(signatures[id(candidate)], signatures[id(prior)])
                            for prior in selected
                        ),
                        default=0.0,
                    )
                ),
            )
            selected.append(best)
            pool.remove(best)
        # Anything left over (when top_n > len(ranked)) keeps its score order.
        if pool:
            selected.extend(pool)
        return selected

    @staticmethod
    def _apply_mentor_slot(
        ranked: list[RankedCandidate], selected: list[RankedCandidate], top_n: int
    ) -> list[RankedCandidate]:
        has_mentor = any(
            candidate.mentor_mentee_link_id is not None for candidate in selected[:top_n]
        )
        if has_mentor or not selected:
            return selected
        top_score = selected[0].score
        mentor_candidates = [
            candidate
            for candidate in ranked
            if candidate.mentor_mentee_link_id is not None and candidate.score >= 0.5 * top_score
        ]
        if not mentor_candidates:
            return selected
        mentor = max(mentor_candidates, key=lambda candidate: candidate.score)

        result = [candidate for candidate in selected if candidate is not mentor]
        if mentor in result:
            result.remove(mentor)
        insert_at = min(_MENTOR_SLOT_POSITION, len(result))
        mentor.tags = list(dict.fromkeys([*mentor.tags, "mentor_mentee_slot"]))
        result.insert(insert_at, mentor)
        return result
