"""Step 5: explanation.

Turns component contributions and warnings into a Russian rationale, pros and
cons. Every number and claim is copied from ``details`` — no new facts are
invented here.
"""

from __future__ import annotations

from app.modules.matching.domain.ports import ComponentContribution

COMPONENT_NAMES: dict[str, str] = {
    "semantic": "смысловое соответствие",
    "domain": "отрасль и отдел",
    "evidence": "подтверждённые кейсы",
    "systems": "системы",
    "commercial": "бюджет",
    "trust": "доверие",
    "availability": "доступность",
    "responsiveness": "скорость ответа",
}

_NO_DATA = "не хватает данных для оценки"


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
