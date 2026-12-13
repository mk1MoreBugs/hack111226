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

# Внутренние пометки движка. Они остаются в ``details`` для трассировки и
# self-check, но ЛПР их не видит: это пробелы данных демо-профиля, а не риск
# конкретного исполнителя. На скоринг они не влияют — только на тексты.
_INTERNAL_NOTES = frozenset(
    {
        "системы заявки не указаны",
        "верификация синтетическая (demo_mode_required)",
        "гарантийный срок не указан",
    }
)


def clip(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def _number(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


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


def _first_number(payload: dict, keys: tuple[str, ...]) -> float | None:
    for key in keys:
        number = _number(payload.get(key))
        if number is not None:
            return number
    return None


def _achievement(plan: float, actual: float, better_direction: str) -> float:
    """How fully a plan/fact pair met its target, in [0, 1] (1 == reached)."""
    if better_direction == "lower":
        if actual <= 0:
            return 1.0
        return clip(plan / actual)
    if plan <= 0:
        return 1.0 if actual >= plan else 0.0
    return clip(actual / plan)


def _is_real_status(status: str) -> bool:
    return (status or "").strip().lower() in ("verified", "real")


def _is_synthetic_case(case: CaseRef) -> bool:
    """A case is synthetic when its flag says so or its verification is not real."""
    return case.is_synthetic or not _is_real_status(case.real_verification_status)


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
            "systems": self._systems(lead_norm, candidate),
            "commercial": self._commercial(lead, candidate),
            "operational": self._operational(candidate, candidate_as_of),
            "trust": self._trust(candidate),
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

        for detail in _flatten_details(components):
            if not detail.startswith("⚠"):
                continue
            note = detail[1:]
            if note in _INTERNAL_NOTES:
                continue
            warnings.append(note)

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
        # Both sides are already canonicalized, so a synonym branch here would be
        # unreachable: canonical forms only ever match exactly or via adjacency.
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
        if not candidate.cases:
            details.append("⚠нет подтверждённых кейсов")
            details.append("⚠нет кейсов для оценки результата")
            details.append("⚠нет кейсов для оценки свежести")
            depth, outcome, freshness = NEUTRAL, NEUTRAL, NEUTRAL
        else:
            depth, depth_detail = self._weighted_depth(
                lead, lead_norm, candidate, evidence_case_ids
            )
            outcome, outcome_detail = self._result_quality(candidate)
            freshness, freshness_detail = self._recency(candidate.cases, as_of)
            details.extend([depth_detail, outcome_detail, freshness_detail])
        raw = clip(0.45 * depth + 0.35 * outcome + 0.20 * freshness)
        return raw, details

    def _weighted_depth(
        self,
        lead: LeadProfile,
        lead_norm: NormalizedLead,
        candidate: CandidateProfile,
        evidence_case_ids: list[str],
    ) -> tuple[float, str]:
        lead_systems = {system for system in lead_norm.systems if data.is_known_system(system)}
        desired_duration = _first_number(
            lead.constraints, ("duration_days", "deadline_days", "desired_duration_days")
        )
        mass = 0.0
        for case in candidate.cases:
            if case.id is not None:
                evidence_case_ids.append(str(case.id))
            relevance = (
                0.4 * self._case_industry_relevance(lead_norm.industry_canon, case)
                + 0.3 * self._case_systems_relevance(lead_systems, case)
                + 0.3 * self._case_comparability(case, lead.budget, desired_duration)
            )
            # Synthetic case evidence still counts, but weighs half as much.
            verification = 0.5 if _is_synthetic_case(case) else 1.0
            mass += relevance * verification
        depth = mass / (mass + 1.0) if mass > 0 else 0.0
        return depth, f"глубина кейсов {depth:.2f} (релевантность × проверяемость)"

    @staticmethod
    def _case_industry_relevance(lead_canon: str, case: CaseRef) -> float:
        if not lead_canon:
            return NEUTRAL
        return 1.0 if data.canonicalize_industry(case.industry) == lead_canon else 0.0

    @staticmethod
    def _case_systems_relevance(lead_systems: set[str], case: CaseRef) -> float:
        if not lead_systems:
            return NEUTRAL
        delivered = [data.canonicalize_system(system) for system in case.delivered_systems]
        if not delivered:
            return 0.0
        levels = [
            max(data.system_match_level(lead_system, system) for system in delivered)
            for lead_system in lead_systems
        ]
        return sum(levels) / len(levels)

    def _case_comparability(
        self, case: CaseRef, lead_budget: float, desired_duration: float | None
    ) -> float:
        budget_fit = NEUTRAL
        cost = _number(case.implementation_cost_rub)
        if cost is not None and lead_budget > 0:
            budget_fit = clip(1.0 - abs(cost - lead_budget) / lead_budget)
        duration_fit = NEUTRAL
        if (
            case.duration_days is not None
            and desired_duration is not None
            and desired_duration > 0
        ):
            duration_fit = clip(1.0 - abs(case.duration_days - desired_duration) / desired_duration)
        return 0.5 * budget_fit + 0.5 * duration_fit

    def _result_quality(self, candidate: CandidateProfile) -> tuple[float, str]:
        plan_scores: list[float] = []
        for case in candidate.cases:
            plan_scores.extend(self._plan_actual_scores(case))
        if plan_scores:
            average = sum(plan_scores) / len(plan_scores)
            return average, (
                f"план/факт: {len(plan_scores)} KPI, среднее достижение {average:.2f}"
            )

        metric_scores: list[float] = []
        for case in candidate.cases:
            for metric in case.metrics:
                score = self._metric_quality(metric, case)
                if score is not None:
                    metric_scores.append(score)
        if metric_scores:
            average = sum(metric_scores) / len(metric_scores)
            return average, (
                f"результаты по метрикам: {len(metric_scores)} метрик, "
                f"средняя оценка {average:.2f}"
            )
        return NEUTRAL, "⚠в кейсах нет измеримых результатов"

    @staticmethod
    def _plan_actual_scores(case: CaseRef) -> list[float]:
        plans, actuals = case.plan_kpis or [], case.actual_kpis or []
        if not plans or not actuals:
            return []

        def key(item: dict) -> str:
            return (
                str(item.get("name") or item.get("metric_code") or item.get("code") or "")
                .strip()
                .lower()
            )

        actual_by_key = {key(item): item for item in actuals if key(item)}
        scores: list[float] = []
        for plan in plans:
            actual = actual_by_key.get(key(plan))
            if actual is None:
                continue
            plan_value = _first_number(plan, ("target", "plan", "value", "target_value"))
            actual_value = _first_number(actual, ("actual", "fact", "value", "actual_value"))
            if plan_value is None or actual_value is None:
                continue
            direction = str(
                plan.get("better_direction") or actual.get("better_direction") or "higher"
            )
            scores.append(_achievement(plan_value, actual_value, direction))
        return scores

    @staticmethod
    def _metric_quality(metric: dict, case: CaseRef) -> float | None:
        improvement = _number(metric.get("improvement_pct"))
        if improvement is not None:
            base = clip(improvement / 50.0)
        else:
            before = _number(metric.get("before"))
            after = _number(metric.get("after"))
            if before is None or after is None or before == 0:
                return None
            if str(metric.get("better_direction") or "higher") == "lower":
                relative = (before - after) / abs(before)
            else:
                relative = (after - before) / abs(before)
            base = clip(relative / 0.5)
        sample = _number(metric.get("sample_size"))
        sample_factor = clip(sample / 100.0) if sample is not None else NEUTRAL
        synthetic = metric.get("is_synthetic") is True or _is_synthetic_case(case)
        verification = 0.6 if synthetic else 1.0
        return base * (0.7 + 0.3 * sample_factor) * verification

    @staticmethod
    def _recency(cases: list[CaseRef], as_of: date | None) -> tuple[float, str]:
        if not cases:
            return NEUTRAL, "⚠нет кейсов для оценки свежести"
        finished = [finish for case in cases if (finish := _parse_date(case.finished_at))]
        if not finished:
            return NEUTRAL, "⚠дата завершения кейсов не указана"
        latest = max(finished)
        if as_of is None:
            return NEUTRAL, "⚠опорная дата для свежести не указана"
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
    def _systems(lead_norm: NormalizedLead, candidate: CandidateProfile) -> tuple[float, list[str]]:
        lead_systems = {system for system in lead_norm.systems if data.is_known_system(system)}
        if not lead_systems:
            if lead_norm.systems:
                return NEUTRAL, ["⚠системы заявки не распознаны (нет в справочнике)"]
            return NEUTRAL, ["⚠системы заявки не указаны"]

        capabilities = candidate.capabilities or {}
        profile_systems: set[str] = set()
        for entry in capabilities.get("system_experience") or []:
            value = entry.get("system") if isinstance(entry, dict) else entry
            if value:
                profile_systems.add(data.canonicalize_system(str(value)))
        case_systems: set[str] = set()
        for case in candidate.cases:
            for value in case.delivered_systems:
                case_systems.add(data.canonicalize_system(value))

        best_per_lead: list[float] = []
        covered: list[str] = []
        for lead_system in sorted(lead_systems):
            best = 0.0
            for system in profile_systems | case_systems:
                level = data.system_match_level(lead_system, system)
                if level <= 0:
                    continue
                confirmed = any(
                    data.canonicalize_system(delivered) == system
                    or (
                        data.system_class(delivered) is not None
                        and data.system_class(delivered) == data.system_class(system)
                    )
                    for delivered in case_systems
                )
                # A delivered case proves the system; a profile claim alone is weaker.
                best = max(best, level * (1.0 if confirmed else 0.8))
            best_per_lead.append(best)
            if best > 0:
                covered.append(f"{lead_system} — {best:.2f}")

        raw = sum(best_per_lead) / len(best_per_lead)
        detail = (
            f"покрытие систем заявки: {', '.join(covered)}"
            if covered
            else "пересечения систем заявки и опыта исполнителя нет"
        )
        return clip(raw), [detail]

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
        capabilities = candidate.capabilities or {}
        details: list[str] = []

        # 1. Share (not count) of cases whose evidence is verified.
        total_cases = len(candidate.cases)
        if not total_cases:
            case_share = NEUTRAL
            details.append("⚠доля проверенных кейсов не определена")
        else:
            verified_cases = sum(
                1 for case in candidate.cases if _is_real_status(case.real_verification_status)
            )
            case_share = verified_cases / total_cases
            details.append(f"проверенных кейсов: {verified_cases} из {total_cases}")

        # 2. Verification status of the profile itself.
        verification = capabilities.get("verification") or {}
        real_status = str(verification.get("real_status") or "").strip().lower()
        if not real_status:
            verification_score = NEUTRAL
            details.append("⚠статус верификации профиля не указан")
        elif real_status in ("verified", "real"):
            verification_score = 1.0
            details.append("профиль верифицирован")
        elif real_status in ("not_verified", "synthetic"):
            verification_score = 0.6
            details.append("⚠верификация синтетическая (demo_mode_required)")
        else:
            verification_score = NEUTRAL
            details.append(f"⚠неизвестный статус верификации: {real_status}")

        # 3. Experience in years (real profile fact).
        experience = _number(capabilities.get("experience_years"))
        if experience is None:
            experience_score = NEUTRAL
            details.append("⚠опыт в годах не указан")
        else:
            experience_score = clip(experience / 10.0)
            details.append(f"опыт {experience:.0f} лет")

        # 4. Warranty for agreed defects (real support term).
        support = capabilities.get("support") or {}
        warranty = _number(support.get("warranty_days_for_agreed_defects"))
        if warranty is None:
            warranty_score = NEUTRAL
            details.append("⚠гарантийный срок не указан")
        else:
            warranty_score = clip(warranty / 180.0)
            details.append(f"гарантия {warranty:.0f} дней")

        # 5. NDA readiness (real security fact).
        nda_ready = (capabilities.get("security") or {}).get("nda_ready")
        if nda_ready is None:
            nda_score = NEUTRAL
            details.append("⚠готовность к NDA не указана")
        else:
            nda_score = 1.0 if nda_ready is True else 0.0
            details.append("готов к NDA" if nda_ready is True else "не готов к NDA")

        raw = clip(
            0.30 * case_share
            + 0.25 * verification_score
            + 0.15 * experience_score
            + 0.15 * warranty_score
            + 0.15 * nda_score
        )
        return raw, details

    # ------------------------------------------------------------------ operational

    @staticmethod
    def _operational(candidate: CandidateProfile, as_of: date | None) -> tuple[float, list[str]]:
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

        hours = _number(availability.get("hours_per_week_after_start"))
        capacity = clip(hours / 20.0) if hours is not None else NEUTRAL

        raw = clip(0.5 * status_score + 0.3 * start_soon + 0.2 * capacity)
        details: list[str] = []
        if status not in ("available", "available_soon"):
            details.append(f"⚠статус доступности: {status or 'не указан'}")
        details.append(f"старт: {earliest.isoformat() if earliest else 'не указан'}")

        # A task-specific confirmation is a genuine operational bonus: the
        # contractor has already reserved capacity for this exact kind of work.
        # It can only add to the score (+0.1), never subtract when absent/false.
        if availability.get("confirmed_for_specific_task") is True:
            raw = clip(raw + 0.1)
            details.append("доступность подтверждена под конкретную задачу (+0.1)")

        # Response time is informational only: it is not a delivery/start signal
        # and therefore never contributes to the operational score.
        communication = (candidate.capabilities or {}).get("communication") or {}
        response_hours = _number(communication.get("usual_response_business_hours"))
        if response_hours is not None and response_hours > 0:
            details.append(f"справочно, обычное время ответа: {response_hours:.0f} ч")
        return raw, details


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
