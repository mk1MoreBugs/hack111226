"""Step 5: explanation.

Turns component contributions and warnings into a Russian rationale, pros and
cons. Every number and claim is copied from ``details`` — no new facts are
invented here.
"""

from __future__ import annotations

import re

from app.modules.matching.domain.ports import ComponentContribution, RankedCandidate

NUMBERS_RE = re.compile(r"\d+")

COMPONENT_NAMES: dict[str, str] = {
    "semantic": "смысловое соответствие",
    "domain": "отрасль и отдел",
    "evidence": "подтверждённые кейсы",
    "systems": "системы",
    "commercial": "бюджет",
    "operational": "готовность к старту",
    "trust": "доверие",
}

_NO_DATA = "не хватает данных для оценки"


def allowed_numbers(candidate: RankedCandidate) -> set[str]:
    """Digit runs a rationale may contain: those already in component details plus
    the derived percentages. This mirrors SelfChecker._rationale_numbers_only_from_details
    exactly, so a rewritten rationale can never break self-check #6.

    The duplicated computation is intentional and pinned by a test; see
    ``app/modules/matching/infra/self_check.py``.
    """
    details_text = " ".join(
        detail for component in candidate.components for detail in component.details
    )
    allowed = set(NUMBERS_RE.findall(details_text))
    # Percentages are derived from contributions/score, not raw data; they are
    # expected in a rationale and therefore allowed explicitly.
    allowed |= {
        str(round(component.contribution / candidate.score * 100))
        for component in candidate.components
        if candidate.score > 0
    }
    return allowed


def rationale_facts(candidate: RankedCandidate) -> dict:
    """Everything a rationale writer may talk about — no new numbers, no raw data.

    Deliberately excludes ``score``, ``fit``, ``confidence`` and any raw float:
    the model must only reuse digits that are already in ``details`` or the
    derived ``share_pct``.
    """
    ordered = sorted(candidate.components, key=lambda item: (-item.contribution, item.key))
    components = []
    for component in ordered:
        share_pct = (
            round(component.contribution / candidate.score * 100) if candidate.score > 0 else 0
        )
        components.append(
            {
                "name": COMPONENT_NAMES.get(component.key, component.key),
                "share_pct": share_pct,
                "details": list(component.details),
            }
        )
    return {
        "rank": candidate.rank,
        "components": components,
        "pros": list(candidate.pros),
        "cons": list(candidate.cons),
        "warnings": list(candidate.warnings),
    }


class Explainer:
    def rationale(
        self, components: list[ComponentContribution], score: float, warnings: list[str]
    ) -> str:
        ordered = sorted(components, key=lambda component: component.contribution, reverse=True)
        top = [component for component in ordered[:3] if component.contribution > 0]
        if not top:
            top = ordered[:3]

        clauses = []
        for component in top:
            pct = round(component.contribution / score * 100) if score > 0 else 0
            name = COMPONENT_NAMES.get(component.key, component.key)
            non_warning_details = [d for d in component.details if not d.startswith("⚠")]
            detail = non_warning_details[0] if non_warning_details else ""
            clause = f"{name} ({pct}%)"
            if detail:
                clause += f": {detail}"
            clauses.append(clause)

        sentences = [f"Лучшее совпадение по {'; '.join(clauses)}."]
        most_serious = self._most_serious(warnings)
        if most_serious:
            sentences.append(f"Ключевая оговорка: {most_serious}.")
        return " ".join(sentences)

    def pros_and_cons(
        self, components: list[ComponentContribution], warnings: list[str]
    ) -> tuple[list[str], list[str]]:
        pros: list[str] = []
        cons: list[str] = []
        for component in components:
            positive = [d for d in component.details if not d.startswith("⚠")]
            if component.raw >= 0.6:
                pros.extend(positive)
            elif component.raw <= 0.3:
                cons.extend(positive)
        cons.extend(warnings)
        pros = list(dict.fromkeys(pros))
        cons = list(dict.fromkeys(cons))
        return pros or [_NO_DATA], cons or [_NO_DATA]

    @staticmethod
    def _most_serious(warnings: list[str]) -> str | None:
        for warning in warnings:
            if "синтетич" in warning or "демонстрацион" in warning:
                return warning
        return warnings[0] if warnings else None
