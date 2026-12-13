"""Step 2: component scoring.

Each component is a pure function ``lead, candidate, normalized -> raw`` where
``raw`` is in [0, 1]. The scorer multiplies raw by the per-profile weight and
produces a ``ComponentContribution`` whose ``contribution`` values sum to the
candidate score. Missing data yields a neutral raw plus a warning, never a
crash and never a fabricated number.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from app.modules.matching.domain.ports import (
    CandidateProfile,
    CaseRef,
    ComponentContribution,
    LeadProfile,
)
from app.modules.matching.infra import data
from app.modules.matching.infra.formatting import format_rub
from app.modules.matching.infra.normalizer import NormalizedCandidate, NormalizedLead, tokenize

NEUTRAL = 0.5


def clip(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    union = left | right
    if not union:
        return 0.0
    return len(left & right) / len(union)


def _parse_date(value: object) -> date | None:
    if not value:
        return None
    text = str(value).strip()
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        try:
            return date.fromisoformat(text)
        except ValueError:
            return None


@dataclass
class ScoredCandidate:
    candidate: CandidateProfile
    components: list[ComponentContribution] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    evidence_case_ids: list[str] = field(default_factory=list)
    score: float = 0.0
    # Full-precision score used only for ranking; ``score`` is the rounded value
    # exposed to users (max 2 decimals). Two candidates that round to the same
    # display score must still be ordered by their true score.
    raw_score: float = 0.0


class Scorer:
    def score(
        self,
        lead: LeadProfile,
        lead_norm: NormalizedLead,
        candidate: CandidateProfile,
        cand_norm: NormalizedCandidate,
        weights: dict[str, float],
        as_of: date | None,
        text_similarity: float,
    ) -> ScoredCandidate:
        components: list[ComponentContribution] = []
        warnings: list[str] = []
        evidence_case_ids: list[str] = []

        # The data snapshot date (availability.as_of) is the honest "today"; the
        # global as_of is only a fallback when a candidate did not state its own.
        candidate_as_of = (
            _parse_date(((candidate.capabilities or {}).get("availability") or {}).get("as_of"))
            or as_of
        )

        raw_values: dict[str, tuple[float, list[str]]] = {
            "semantic": self._semantic(lead_norm, cand_norm, text_similarity),
            "domain": self._domain(lead_norm, cand_norm),
            "evidence": self._evidence(
                lead, lead_norm, candidate, candidate_as_of, evidence_case_ids
            ),
            "systems": self._systems(lead_norm, cand_norm),
            "commercial": self._commercial(lead, candidate),
            "trust": self._trust(candidate),
            "availability": self._availability(candidate, candidate_as_of),
            "responsiveness": self._responsiveness(candidate),
        }

        for key in data.COMPONENT_KEYS:
            raw, details = raw_values[key]
            weight = weights.get(key, 0.0)
            components.append(
                ComponentContribution(
                    key=key,
                    raw=round(raw, 6),
                    weight=weight,
                    contribution=round(raw * weight, 6),
                    details=details,
                )
            )

        # Honesty: never present a synthetic/unverified profile as real.
        verification = (candidate.capabilities or {}).get("verification") or {}
        if verification.get("real_status") == "not_verified" or any(
            case.is_synthetic or case.real_verification_status == "not_verified"
            for case in candidate.cases
        ):
            warnings.append("кейс демонстрационный, не подтверждён реальным заказчиком")

        for detail in _flatten_details(components):
            if detail.startswith("⚠"):
                warnings.append(detail[1:])

        raw_score = sum(component.contribution for component in components)
        score = round(raw_score, 2)
        return ScoredCandidate(
            candidate=candidate,
            components=components,
            warnings=_dedupe(warnings),
            evidence_case_ids=evidence_case_ids,
            score=score,
            raw_score=raw_score,
        )

    # ------------------------------------------------------------------ semantic

    def _semantic(
        self,
        lead_norm: NormalizedLead,
        cand_norm: NormalizedCandidate,
        text_similarity: float,
    ) -> tuple[float, list[str]]:
        task_type_match = self._task_type_match(lead_norm.task_type, cand_norm.task_type_counts)
        raw = clip(0.6 * task_type_match + 0.4 * text_similarity)
        details = []
        if lead_norm.task_type:
            verdict = (
                "совпал"
                if task_type_match >= 1
                else "смежный"
                if task_type_match > 0
                else "не совпал"
            )
            task_label = data.task_type_label(lead_norm.task_type)
            details.append(f"тип задачи заявки «{task_label}» {verdict} с профилем")
        else:
            details.append("⚠тип задачи заявки не определён")
        details.append(f"смысловая близость текста {text_similarity:.2f}")
        return raw, details

    @staticmethod
    def _task_type_match(lead_type: str, counts: dict) -> float:
        if not lead_type or not counts:
            return 0.0
        dominant = max(
            counts,
            key=lambda task: (counts[task], -data.TASK_TYPE_ORDER.index(task)),
        )
        if lead_type == dominant:
            return 1.0
        if counts.get(lead_type, 0) > 0:
            return 0.5
        if lead_type in data.TASK_TYPE_ADJACENCY.get(dominant, ()):
            return 0.5
        return 0.0

    # ------------------------------------------------------------------ domain

    def _domain(
        self, lead_norm: NormalizedLead, cand_norm: NormalizedCandidate
    ) -> tuple[float, list[str]]:
        industry_raw, industry_detail = self._industry_match(
            lead_norm.industry_canon, cand_norm.industries_canon
        )
        department_raw, department_detail = self._department_match(
            lead_norm.tokens, cand_norm.department
        )
        raw = clip(0.6 * industry_raw + 0.4 * department_raw)
        return raw, [detail for detail in (industry_detail, department_detail) if detail]

    @staticmethod
    def _industry_match(lead_canon: str, cand_canons: set[str]) -> tuple[float, str | None]:
        if not lead_canon:
            return NEUTRAL, "⚠отрасль заявки не указана"
        if not cand_canons:
            return NEUTRAL, "⚠отрасли исполнителя не указаны"
        if lead_canon in cand_canons:
            return 1.0, f"совпадение отрасли «{lead_canon}»"
        for canon in cand_canons:
            if canon in data.industry_synonyms(lead_canon):
                return 0.8, f"отрасль «{canon}» — синоним «{lead_canon}»"
        for canon in cand_canons:
            if canon in data.adjacent_industries(lead_canon):
                return 0.4, f"отрасль «{canon}» смежна с «{lead_canon}»"
        return 0.0, f"отрасли не совпали (заявка «{lead_canon}»)"

    @staticmethod
    def _department_match(
        lead_tokens: set[str], department: str | None
    ) -> tuple[float, str | None]:
        if not department:
            return 0.0, None
        department_tokens = tokenize(department)
        if not department_tokens:
            return 0.0, None
        if department_tokens & lead_tokens:
            return 1.0, f"отдел исполнителя «{department}» упомянут в заявке"
        return 0.0, None

    # ------------------------------------------------------------------ evidence

    def _evidence(
        self,
        lead: LeadProfile,
        lead_norm: NormalizedLead,
        candidate: CandidateProfile,
        as_of: date | None,
        evidence_case_ids: list[str],
    ) -> tuple[float, list[str]]:
        details: list[str] = []
        case_depth = self._case_depth(lead_norm.industry_canon, candidate, evidence_case_ids)
        kpi_overlap = self._kpi_overlap(lead, candidate)
        recency = self._recency(candidate.cases, as_of)

        details.append(case_depth[1])
        if kpi_overlap[1]:
            details.append(kpi_overlap[1])
        if recency[1]:
            details.append(recency[1])
        if not candidate.cases:
            details.append("⚠нет подтверждённых кейсов")

        raw = clip(0.5 * case_depth[0] + 0.3 * kpi_overlap[0] + 0.2 * recency[0])
        return raw, details

    def _case_depth(
        self, lead_canon: str, candidate: CandidateProfile, evidence_case_ids: list[str]
    ) -> tuple[float, str]:
        if not lead_canon:
            for case in candidate.cases:
                if case.id is not None:
                    evidence_case_ids.append(str(case.id))
            return NEUTRAL, "отрасль не указана — кейсы не отфильтрованы по отрасли"
        matching = [
            case
            for case in candidate.cases
            if data.canonicalize_industry(case.industry) == lead_canon
        ]
        for case in matching:
            if case.id is not None:
                evidence_case_ids.append(str(case.id))
        if not matching:
            return 0.0, "0 кейсов в отрасли заявки"
        return clip(len(matching) / 3), f"{len(matching)} кейсов в отрасли заявки"

    def _kpi_overlap(
        self, lead: LeadProfile, candidate: CandidateProfile
    ) -> tuple[float, str | None]:
        kpis = lead.target_kpis or []
        if not kpis:
            return NEUTRAL, "⚠KPI заявки не указаны"
        case_metric_tokens: list[set[str]] = []
        for case in candidate.cases:
            for metric in case.metrics:
                name = str(metric.get("name") or metric.get("metric_code") or "")
                tokens = tokenize(name)
                if tokens:
                    case_metric_tokens.append(tokens)
        if not case_metric_tokens:
            return 0.0, "в кейсах нет метрик для сравнения с KPI заявки"
        matched = 0
        for kpi in kpis:
            kpi_tokens = tokenize(str(kpi.get("name") or kpi.get("code") or ""))
            if kpi_tokens and any(kpi_tokens & tokens for tokens in case_metric_tokens):
                matched += 1
        return clip(matched / len(kpis)), f"совпало KPI: {matched} из {len(kpis)}"

    @staticmethod
    def _recency(cases: list[CaseRef], as_of: date | None) -> tuple[float, str | None]:
        if not cases:
            return 0.0, None
        finished = [finish for case in cases if (finish := _parse_date(case.finished_at))]
        if not finished:
            return 0.1, "⚠дата завершения кейсов не указана"
        latest = max(finished)
        if as_of is None:
            return NEUTRAL, "опорная дата для свежести не указана"
        days = (as_of - latest).days
        if days < 90:
            return 1.0, f"последний кейс завершён {latest.isoformat()} (свежий)"
        if days < 180:
            return 0.6, f"последний кейс завершён {latest.isoformat()}"
        if days < 365:
            return 0.3, f"последний кейс завершён {latest.isoformat()}"
        return 0.1, f"последний кейс завершён {latest.isoformat()} (старше года)"

    # ------------------------------------------------------------------ systems

    @staticmethod
    def _systems(
        lead_norm: NormalizedLead, cand_norm: NormalizedCandidate
    ) -> tuple[float, list[str]]:
        if not lead_norm.systems:
            return NEUTRAL, ["⚠системы заявки не указаны"]
        raw = jaccard(lead_norm.systems, cand_norm.systems)
        matched = sorted(lead_norm.systems & cand_norm.systems)
        detail = f"системы: {', '.join(matched) if matched else 'нет пересечения'}"
        return raw, [detail]

    # ------------------------------------------------------------------ commercial

    def _commercial(
        self, lead: LeadProfile, candidate: CandidateProfile
    ) -> tuple[float, list[str]]:
        pricing = (candidate.capabilities or {}).get("pricing")
        if not pricing:
            return NEUTRAL, ["⚠прайсинг исполнителя не указан"]
        minimum = pricing.get("minimum_full_project_budget_rub")
        typical = pricing.get("typical_full_project_budget_range") or {}
        pilot = pricing.get("paid_pilot_budget_range") or {}

        affordability = self._affordability(lead.budget, minimum, typical.get("min"))
        pilot_fit = self._pilot_fit(lead.budget, pilot)
        headroom = self._headroom(lead.budget, minimum)

        raw = clip(0.6 * affordability + 0.2 * pilot_fit + 0.2 * headroom)
        details: list[str] = []
        if minimum is not None:
            minimum_f = float(minimum)
            if minimum_f > 0 and lead.budget < minimum_f:
                details.append(
                    f"бюджет заявки {format_rub(lead.budget)} ниже минимума исполнителя "
                    f"{format_rub(minimum_f)}"
                )
            elif minimum_f > 0:
                ratio = lead.budget / minimum_f
                ratio_text = f"{ratio:.1f}"
                if ratio_text.endswith(".0"):
                    ratio_text = ratio_text[:-2]
                details.append(
                    f"бюджет заявки {format_rub(lead.budget)} покрывает минимум исполнителя "
                    f"{format_rub(minimum_f)} с запасом ×{ratio_text}"
                )
        if pilot_fit >= 1.0:
            details.append("внедрение входит в 10–30% бюджета")
        return raw, details

    @staticmethod
    def _affordability(budget: float, minimum: object, tmin: object) -> float:
        if minimum is None:
            return NEUTRAL
        minimum_f = float(minimum)
        if tmin is not None:
            tmin_f = float(tmin)
            if budget >= tmin_f:
                return 1.0
            if budget >= tmin_f * 0.8:
                return 0.7
            return 0.4
        return 1.0 if budget >= minimum_f else 0.0

    @staticmethod
    def _pilot_fit(budget: float, pilot: dict) -> float:
        pmin = pilot.get("min")
        pmax = pilot.get("max")
        if pmin is None or pmax is None or budget <= 0:
            return NEUTRAL
        lo, hi = 0.1 * budget, 0.3 * budget
        pmin_f, pmax_f = float(pmin), float(pmax)
        if pmax_f <= pmin_f:
            return 0.0
        overlap = max(0.0, min(pmax_f, hi) - max(pmin_f, lo)) / (pmax_f - pmin_f)
        return clip(overlap)

    @staticmethod
    def _headroom(budget: float, minimum: object) -> float:
        if minimum is None:
            return NEUTRAL
        minimum_f = float(minimum)
        if minimum_f <= 0:
            return 1.0
        return clip((budget - minimum_f) / minimum_f)

    # ------------------------------------------------------------------ trust

    @staticmethod
    def _trust(candidate: CandidateProfile) -> tuple[float, list[str]]:
        verification = (candidate.capabilities or {}).get("verification") or {}
        real_status = verification.get("real_status")

        if candidate.verified:
            verification_raw = 0.6 if real_status == "not_verified" else 1.0
        else:
            verification_raw = 0.0

        total_cases = len(candidate.cases)
        case_count_norm = min(5, total_cases) / 5.0

        reviews = (candidate.capabilities or {}).get("reviews")
        reviews_raw = NEUTRAL if not reviews else clip(float(reviews) / 5.0)

        raw = clip(0.5 * verification_raw + 0.3 * case_count_norm + 0.2 * reviews_raw)
        details: list[str] = []
        if candidate.verified and real_status == "not_verified":
            details.append("⚠верификация синтетическая")
        elif candidate.verified:
            details.append("профиль верифицирован")
        details.append(f"всего кейсов: {total_cases}")
        return raw, details

    # ------------------------------------------------------------------ availability

    @staticmethod
    def _availability(candidate: CandidateProfile, as_of: date | None) -> tuple[float, list[str]]:
        availability = (candidate.capabilities or {}).get("availability") or {}
        status = availability.get("status")
        if status == "available":
            status_score = 1.0
        elif status == "available_soon":
            status_score = 0.6
        else:
            status_score = NEUTRAL

        earliest = _parse_date(availability.get("earliest_start_date"))
        start_soon = NEUTRAL
        if earliest is not None and as_of is not None:
            start_soon = 1.0 if (earliest - as_of).days <= 14 else 0.0

        hours = availability.get("hours_per_week_after_start")
        capacity = clip(float(hours) / 20.0) if isinstance(hours, (int, float)) else NEUTRAL

        raw = clip(0.5 * status_score + 0.3 * start_soon + 0.2 * capacity)
        details: list[str] = []
        if status not in ("available", "available_soon"):
            details.append(f"⚠статус доступности: {status or 'не указан'}")
        details.append(f"старт: {earliest.isoformat() if earliest else 'не указан'}")
        return raw, details

    # ------------------------------------------------------------------ responsiveness

    @staticmethod
    def _responsiveness(candidate: CandidateProfile) -> tuple[float, list[str]]:
        communication = (candidate.capabilities or {}).get("communication") or {}
        hours = communication.get("usual_response_business_hours")
        if isinstance(hours, (int, float)) and hours > 0:
            return clip(4.0 / float(hours)), [f"обычное время ответа: {hours} ч"]
        return NEUTRAL, ["⚠время ответа не указано"]


def _flatten_details(components: list[ComponentContribution]) -> list[str]:
    for component in components:
        yield from component.details


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
