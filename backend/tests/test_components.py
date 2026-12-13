"""Unit tests for the matching engine steps.

Covers the three pure steps of the rule-based engine:

* normalizer (text canonicalization, task-type detection, systems extraction),
* TF-IDF similarity over character n-grams (the semantic component's input),
* hard filters (budget / availability / compliance),
* scorer (semantic, domain, commercial and systems components).

Everything here is deterministic and needs no database: the fixtures are the
domain dataclasses from ``app.modules.matching.domain.ports`` and the weights
profile ``balanced`` from ``app.modules.matching.infra.data``.
"""

from __future__ import annotations

import uuid
from datetime import date

from app.modules.matching.domain.ports import COMPONENT_KEYS, CandidateProfile, CaseRef, LeadProfile
from app.modules.matching.infra import data
from app.modules.matching.infra.calibrator import Calibrator
from app.modules.matching.infra.filters import HardFilter
from app.modules.matching.infra.normalizer import Normalizer, tokenize
from app.modules.matching.infra.scorer import NEUTRAL, ScoredCandidate, Scorer
from app.modules.matching.infra.similarity import CharNgramSimilarity


def _lead(
    *,
    title: str = "",
    industry: str = "",
    pain: str = "",
    budget: float = 300_000.0,
    constraints: dict | None = None,
    diagnostic_profile: dict | None = None,
) -> LeadProfile:
    return LeadProfile(
        lead_id=uuid.uuid4(),
        title=title,
        industry=industry,
        pain=pain,
        budget=budget,
        constraints=constraints or {},
        baseline={},
        target_kpis=[],
        diagnostic_profile=diagnostic_profile or {},
    )


def _candidate(
    *,
    name: str = "исполнитель",
    capabilities: dict | None = None,
    cases: list[CaseRef] | None = None,
) -> CandidateProfile:
    return CandidateProfile(
        performer_profile_id=uuid.uuid4(),
        mentor_mentee_link_id=None,
        name=name,
        capabilities=capabilities or {},
        cases=cases or [],
        verified=False,
        search_text="",
        capabilities_digest="",
    )


def _case(**overrides) -> CaseRef:
    defaults = dict(
        id="case-1",
        industry="",
        task="",
        metrics=[],
        plan_kpis=[],
        actual_kpis=[],
        delivered_systems=[],
        implementation_cost_rub=None,
        duration_days=None,
        finished_at="2026-09-30",
        is_synthetic=False,
        real_verification_status="real",
    )
    defaults.update(overrides)
    return CaseRef(**defaults)


def _component(scored: ScoredCandidate, key: str):
    return next(c for c in scored.components if c.key == key)


def _score(
    *,
    lead: LeadProfile | None = None,
    candidate: CandidateProfile,
    as_of: date | None = None,
) -> ScoredCandidate:
    lead = lead or _lead(title="заявка", pain="нужно автоматизировать обработку")
    lead_norm = Normalizer().normalize_lead(lead)
    return Scorer().score(
        lead,
        lead_norm,
        candidate,
        Normalizer().normalize_candidate(candidate),
        data.weights_for("balanced"),
        as_of=as_of,
        text_similarity=0.0,
    )


# ---------------------------------------------------------------------------
# Normalizer
# ---------------------------------------------------------------------------


def test_canonicalize_industry() -> None:
    assert data.canonicalize_industry("Опт") == "оптовая торговля"
    assert data.canonicalize_industry("retail") == "ритейл"
    # Unknown input passes through unchanged, lower-cased.
    assert data.canonicalize_industry("неизвестная отрасль") == "неизвестная отрасль"
    # Case-insensitive and ё → е normalization.
    assert data.canonicalize_industry("ФинТех") == "финтех"


def test_tokenize() -> None:
    # Stop words ("для", "что", "это") and tokens shorter than 3 chars ("кп",
    # "1с") are dropped; the only kept token is "классифицировать".
    tokens = tokenize("Для Что это классифицировать КП 1С!")
    assert tokens == {"классифицировать"}
    assert "для" not in tokens
    # A standalone stop word never survives tokenization.
    assert "для" not in tokenize("для для для")


def test_detect_task_type() -> None:
    normalizer = Normalizer()
    assert normalizer.detect_dominant_task_type("классифицировать обращения") == "classification"
    assert normalizer.detect_dominant_task_type("извлечь реквизиты из счёта") == "extraction"
    assert normalizer.detect_dominant_task_type("помощник по базе знаний") == "assistant"
    assert (
        normalizer.detect_dominant_task_type("подготовить коммерческое предложение")
        == "document_drafting"
    )


def test_extract_systems() -> None:
    lead = _lead(constraints={"systems": ["amoCRM"]})
    systems = Normalizer().extract_systems(lead, "записать в Битрикс24")
    assert "amocrm" in systems
    assert "битрикс24" in systems


# ---------------------------------------------------------------------------
# TF-IDF similarity
# ---------------------------------------------------------------------------


def _similarity(query: str, documents: list[tuple[str, str]]) -> dict[str, float]:
    return CharNgramSimilarity().similarities(query, documents)


def test_char_ngram_similarity_handles_morphology() -> None:
    # "автоматизировать/автоматизация" и "обработку/обработки" не совпадают как
    # токены, но делят character n-граммы.
    lead = _lead(title="нужно автоматизировать обработку заявок")
    query = Normalizer().normalize_lead(lead).text
    similar = Normalizer().normalize_candidate(
        _candidate(capabilities={"business_tasks": ["автоматизация обработки заявок"]})
    )
    unrelated = Normalizer().normalize_candidate(
        _candidate(capabilities={"business_tasks": ["доставка грузов по городу"]})
    )
    documents = [("similar", similar.text), ("unrelated", unrelated.text)]

    scores = _similarity(query, documents)

    assert scores["similar"] > scores["unrelated"]
    assert 0.0 <= scores["similar"] <= 1.0
    # The same corpus and query always produce the same numbers (golden tests).
    assert scores == _similarity(query, documents)


def test_char_ngram_similarity_edge_cases() -> None:
    assert _similarity("заявка", []) == {}
    # A corpus of too-short words has no n-grams at all: zero, not an exception.
    assert _similarity("заявка", [("short", "1с")]) == {"short": 0.0}
    assert _similarity("", [("candidate", "автоматизация обработки")]) == {"candidate": 0.0}


# ---------------------------------------------------------------------------
# Hard filters
# ---------------------------------------------------------------------------


def test_budget_below_minimum() -> None:
    lead = _lead(title="заявка", pain="нужно автоматизировать обработку")

    over = _candidate(capabilities={"pricing": {"minimum_full_project_budget_rub": 400_000}})
    under = _candidate(capabilities={"pricing": {"minimum_full_project_budget_rub": 200_000}})

    passed, rejected = HardFilter().apply(lead, [over, under])

    assert [c.name for c in passed] == [under.name]
    assert len(rejected) == 1
    assert rejected[0].filter_code == "budget_below_minimum"
    assert rejected[0].name == over.name


def test_unavailable() -> None:
    lead = _lead(title="заявка", pain="нужно автоматизировать обработку")

    busy = _candidate(capabilities={"availability": {"status": "unavailable"}})
    free = _candidate(capabilities={"availability": {"status": "available"}})

    passed, rejected = HardFilter().apply(lead, [busy, free])

    assert [c.name for c in passed] == [free.name]
    assert len(rejected) == 1
    assert rejected[0].filter_code == "unavailable"
    assert rejected[0].name == busy.name


def test_compliance_conflict() -> None:
    lead = _lead(
        title="заявка",
        pain="нужно автоматизировать обработку",
        constraints={"deployment": "on_prem"},
    )

    no_modes = _candidate(name="no-modes")
    empty_modes = _candidate(
        name="empty-modes", capabilities={"security": {"supported_deployment_modes": []}}
    )
    allowed = _candidate(
        name="allowed",
        capabilities={
            "security": {"supported_deployment_modes": ["client_server_with_external_ai_api"]}
        },
    )

    passed, rejected = HardFilter().apply(lead, [no_modes, empty_modes, allowed])

    assert [c.name for c in passed] == ["allowed"]
    assert {r.name for r in rejected} == {"no-modes", "empty-modes"}
    assert all(r.filter_code == "compliance_conflict" for r in rejected)


# ---------------------------------------------------------------------------
# Scorer
# ---------------------------------------------------------------------------


def test_semantic_task_type_match() -> None:
    lead = _lead(title="классифицировать лиды", pain="нужно классифицировать обращения")
    lead_norm = Normalizer().normalize_lead(lead)

    related = _candidate(
        name="classification",
        capabilities={
            "business_tasks": ["классификация входящих обращений"],
            "ai_capabilities": ["агент классификации лидов"],
            "search_text": "классификация лидов и обращений",
        },
    )
    unrelated = _candidate(
        name="delivery",
        capabilities={
            "business_tasks": ["логистика и доставка грузов"],
            "ai_capabilities": ["маршрутизация курьеров"],
            "search_text": "доставка грузов по городу",
        },
    )

    weights = data.weights_for("balanced")
    match = Scorer().score(
        lead,
        lead_norm,
        related,
        Normalizer().normalize_candidate(related),
        weights,
        as_of=None,
        text_similarity=0.0,
    )
    mismatch = Scorer().score(
        lead,
        lead_norm,
        unrelated,
        Normalizer().normalize_candidate(unrelated),
        weights,
        as_of=None,
        text_similarity=0.0,
    )

    assert _component(match, "semantic").raw >= 0.6
    assert _component(mismatch, "semantic").raw < 0.6


def test_domain_industry_match() -> None:
    lead = _lead(industry="оптовая торговля", pain="нужно автоматизировать обработку")
    lead_norm = Normalizer().normalize_lead(lead)

    same = _candidate(capabilities={"industries": ["оптовая торговля"]})
    other = _candidate(capabilities={"industries": ["доставка"]})

    weights = data.weights_for("balanced")
    hit = Scorer().score(
        lead,
        lead_norm,
        same,
        Normalizer().normalize_candidate(same),
        weights,
        as_of=None,
        text_similarity=0.0,
    )
    miss = Scorer().score(
        lead,
        lead_norm,
        other,
        Normalizer().normalize_candidate(other),
        weights,
        as_of=None,
        text_similarity=0.0,
    )

    assert _component(hit, "domain").raw >= 0.6
    assert _component(miss, "domain").raw < 0.6


def test_commercial_no_pricing_neutral() -> None:
    lead = _lead(title="заявка", pain="нужно автоматизировать обработку")
    lead_norm = Normalizer().normalize_lead(lead)

    candidate = _candidate()
    weights = data.weights_for("balanced")
    scored = Scorer().score(
        lead,
        lead_norm,
        candidate,
        Normalizer().normalize_candidate(candidate),
        weights,
        as_of=None,
        text_similarity=0.0,
    )

    commercial = _component(scored, "commercial")
    assert commercial.raw == NEUTRAL
    assert any(detail.startswith("⚠") for detail in commercial.details)


def test_systems_empty_neutral() -> None:
    lead = _lead(
        title="заявка",
        pain="нужно автоматизировать обработку обращений",
        constraints={},
    )
    lead_norm = Normalizer().normalize_lead(lead)
    assert lead_norm.systems == set()

    candidate = _candidate()
    weights = data.weights_for("balanced")
    scored = Scorer().score(
        lead,
        lead_norm,
        candidate,
        Normalizer().normalize_candidate(candidate),
        weights,
        as_of=None,
        text_similarity=0.0,
    )

    systems = _component(scored, "systems")
    assert systems.raw == NEUTRAL
    assert any("⚠системы заявки не указаны" in detail for detail in systems.details)


def test_internal_engine_notes_do_not_reach_user_warnings() -> None:
    """Пробелы демо-данных остаются в details, но ЛПР их в подборке не видит."""
    lead = _lead(title="заявка", pain="нужно автоматизировать обработку обращений", constraints={})
    candidate = _candidate(capabilities={"verification": {"real_status": "not_verified"}})
    scored = _score(lead=lead, candidate=candidate)

    hidden = {
        "системы заявки не указаны",
        "верификация синтетическая (demo_mode_required)",
        "гарантийный срок не указан",
    }
    assert hidden & set(scored.warnings) == set()
    # Трассировка для self-check сохраняется: скрыт только пользовательский текст.
    assert any("demo_mode_required" in d for d in _component(scored, "trust").details)
    assert any("гарантийный срок не указан" in d for d in _component(scored, "trust").details)
    assert any("системы заявки не указаны" in d for d in _component(scored, "systems").details)


# ---------------------------------------------------------------------------
# Weights / confidence
# ---------------------------------------------------------------------------


def test_weight_profiles_match_component_keys() -> None:
    for profile in data.WEIGHTS_PROFILES:
        weights = data.weights_for(profile)
        assert set(weights) == set(COMPONENT_KEYS), profile
        assert abs(sum(weights.values()) - 1.0) <= 1e-9, profile


def test_confidence_is_share_of_components_in_unit_interval() -> None:
    lead = _lead(title="заявка", pain="нужно автоматизировать обработку")
    empty = _candidate(capabilities={})
    rich = _candidate(
        capabilities={
            "industries": ["оптовая торговля"],
            "business_tasks": ["автоматизация обработки"],
            "pricing": {"minimum_full_project_budget_rub": 100_000},
            "availability": {"status": "available"},
            "experience_years": 7,
            "support": {"warranty_days_for_agreed_defects": 30},
            "security": {"nda_ready": True},
            "verification": {"real_status": "real"},
            "system_experience": [{"system": "CRM"}],
        },
        cases=[_case(delivered_systems=["CRM"], implementation_cost_rub=250_000)],
    )

    empty_scored = _score(lead=lead, candidate=empty)
    rich_scored = _score(lead=lead, candidate=rich)

    for scored in (empty_scored, rich_scored):
        confidence = Calibrator()._confidence(scored)
        assert 0.0 <= confidence <= 1.0
    assert Calibrator()._confidence(rich_scored) > Calibrator()._confidence(empty_scored)


# ---------------------------------------------------------------------------
# Systems: exact / class / adjacent / breadth / case-only evidence
# ---------------------------------------------------------------------------


def _systems_raw(lead_systems: list[str], candidate: CandidateProfile):
    lead = _lead(
        title="",
        pain="",
        constraints={"systems": lead_systems} if lead_systems else {},
    )
    return _component(_score(lead=lead, candidate=candidate), "systems")


def test_systems_exact_confirmed_by_case_is_full() -> None:
    candidate = _candidate(
        capabilities={"system_experience": [{"system": "CRM"}]},
        cases=[_case(delivered_systems=["CRM"])],
    )
    assert _systems_raw(["CRM"], candidate).raw == 1.0


def test_systems_profile_only_is_weaker_than_case_confirmed() -> None:
    profile_only = _candidate(capabilities={"system_experience": [{"system": "CRM"}]})
    case_confirmed = _candidate(
        capabilities={"system_experience": [{"system": "CRM"}]},
        cases=[_case(delivered_systems=["CRM"])],
    )
    assert _systems_raw(["CRM"], case_confirmed).raw > _systems_raw(["CRM"], profile_only).raw
    assert _systems_raw(["CRM"], profile_only).raw == 0.8


def test_systems_same_class_scores_six_tenths() -> None:
    # The lead asks for a CRM; amoCRM/Битрикс24 belong to the same class.
    candidate = _candidate(
        capabilities={"system_experience": [{"system": "amoCRM"}]},
        cases=[_case(delivered_systems=["amoCRM"])],
    )
    assert _systems_raw(["CRM"], candidate).raw == 0.6


def test_systems_case_delivered_system_counts_without_profile_claim() -> None:
    candidate = _candidate(cases=[_case(delivered_systems=["Битрикс24"])])
    assert _systems_raw(["CRM"], candidate).raw == 0.6


def test_systems_adjacent_class_scores_three_tenths() -> None:
    # CRM and ERP are adjacent: not interchangeable, but a real bridge.
    candidate = _candidate(
        capabilities={"system_experience": [{"system": "1С:УНФ"}]},
        cases=[_case(delivered_systems=["1С:УНФ"])],
    )
    assert _systems_raw(["CRM"], candidate).raw == 0.3


def test_systems_breadth_does_not_lower_the_score() -> None:
    narrow = _candidate(
        capabilities={"system_experience": [{"system": "CRM"}]},
        cases=[_case(delivered_systems=["CRM"])],
    )
    broad = _candidate(
        capabilities={
            "system_experience": [
                {"system": "CRM"},
                {"system": "Telegram"},
                {"system": "DataLens"},
                {"system": "каталог и прайс"},
            ]
        },
        cases=[_case(delivered_systems=["CRM", "Telegram", "DataLens", "каталог и прайс"])],
    )
    assert _systems_raw(["CRM"], broad).raw == _systems_raw(["CRM"], narrow).raw == 1.0


def test_systems_unknown_lead_systems_are_filtered_to_neutral() -> None:
    candidate = _candidate(
        capabilities={"system_experience": [{"system": "каталог и прайс"}]},
    )
    systems = _systems_raw(["каталог и прайс"], candidate)
    assert systems.raw == NEUTRAL
    # Specified but unrecognised is a different gap than "not specified at all".
    assert any("⚠системы заявки не распознаны" in detail for detail in systems.details)


# ---------------------------------------------------------------------------
# Evidence: plan/actual, metrics, missing data
# ---------------------------------------------------------------------------


def test_evidence_plan_actual_achieved_beats_missed() -> None:
    achieved = _candidate(
        cases=[
            _case(
                plan_kpis=[{"name": "время обработки", "target": 20, "better_direction": "lower"}],
                actual_kpis=[{"name": "время обработки", "actual": 20}],
            )
        ]
    )
    missed = _candidate(
        cases=[
            _case(
                plan_kpis=[{"name": "время обработки", "target": 20, "better_direction": "lower"}],
                actual_kpis=[{"name": "время обработки", "actual": 40}],
            )
        ]
    )

    achieved_component = _component(_score(candidate=achieved), "evidence")
    missed_component = _component(_score(candidate=missed), "evidence")

    assert achieved_component.raw > missed_component.raw
    assert any("план/факт" in detail for detail in achieved_component.details)


def test_evidence_missing_results_is_neutral_with_warning() -> None:
    candidate = _candidate(cases=[_case(metrics=[])])
    evidence = _component(_score(candidate=candidate), "evidence")
    # Depth/freshness still exist, but the result part is neutral and flagged.
    assert any("⚠в кейсах нет измеримых результатов" in detail for detail in evidence.details)


def test_evidence_metrics_improvement_drives_the_score() -> None:
    strong = _candidate(
        cases=[
            _case(
                metrics=[
                    {
                        "name": "время обработки",
                        "improvement_pct": 80,
                        "sample_size": 100,
                        "is_synthetic": False,
                        "better_direction": "lower",
                    }
                ]
            )
        ]
    )
    weak = _candidate(
        cases=[
            _case(
                metrics=[
                    {
                        "name": "время обработки",
                        "improvement_pct": 10,
                        "sample_size": 100,
                        "is_synthetic": False,
                        "better_direction": "lower",
                    }
                ]
            )
        ]
    )

    strong_component = _component(_score(candidate=strong), "evidence")
    weak_component = _component(_score(candidate=weak), "evidence")

    assert strong_component.raw > weak_component.raw
    assert any("результаты по метрикам" in detail for detail in strong_component.details)


def test_evidence_synthetic_case_weighs_less() -> None:
    real = _candidate(
        cases=[
            _case(
                delivered_systems=["CRM"],
                real_verification_status="real",
                is_synthetic=False,
            )
        ]
    )
    synthetic = _candidate(
        cases=[
            _case(
                delivered_systems=["CRM"],
                real_verification_status="not_verified",
                is_synthetic=True,
            )
        ]
    )
    lead = _lead(title="заявка", pain="нужно вести CRM", constraints={"systems": ["CRM"]})
    assert _component(_score(lead=lead, candidate=real), "evidence").raw > _component(
        _score(lead=lead, candidate=synthetic), "evidence"
    ).raw


# ---------------------------------------------------------------------------
# Trust: real facts, synthetic warning, no reviews
# ---------------------------------------------------------------------------


def test_trust_uses_real_facts_and_penalises_synthetic() -> None:
    synthetic = _candidate(
        capabilities={
            "experience_years": 7,
            "support": {"warranty_days_for_agreed_defects": 30},
            "security": {"nda_ready": True},
            "verification": {"real_status": "not_verified"},
            "reviews": 5.0,
        },
        cases=[_case(real_verification_status="not_verified", is_synthetic=True)],
    )
    trusted = _candidate(
        capabilities={
            "experience_years": 7,
            "support": {"warranty_days_for_agreed_defects": 30},
            "security": {"nda_ready": True},
            "verification": {"real_status": "verified"},
        },
        cases=[_case(real_verification_status="verified", is_synthetic=False)],
    )

    synthetic_component = _component(_score(candidate=synthetic), "trust")
    trusted_component = _component(_score(candidate=trusted), "trust")

    assert trusted_component.raw > synthetic_component.raw
    assert any("demo_mode_required" in detail for detail in synthetic_component.details)
    # ``reviews`` is no longer an input: a fake 5.0 cannot lift trust.
    assert not any("отзыв" in detail.lower() for detail in synthetic_component.details)


def test_trust_missing_inputs_are_neutral_not_zero() -> None:
    candidate = _candidate(capabilities={}, cases=[])
    trust = _component(_score(candidate=candidate), "trust")
    assert trust.raw == NEUTRAL
    assert sum(1 for detail in trust.details if detail.startswith("⚠")) >= 4
