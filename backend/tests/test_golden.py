"""Golden-set tests for the rule-hybrid matching engine.

The golden set (``supabase/contractors_v2.json``) is used only to *check* the
ranking produced by the engine; it never feeds into candidate construction.
"""

from __future__ import annotations

import math
import uuid

from app.core.serialization import stable_json
from app.modules.matching.domain.ports import CandidateProfile, CaseRef, LeadProfile
from tests import helpers

TOP_N = 5
TARGET_PRECISION_AT_1 = 8
TARGET_NDCG_AT_3 = 0.7


def _uuid_to_demo(dataset: dict) -> dict[uuid.UUID, str]:
    ns = uuid.NAMESPACE_URL
    return {
        uuid.uuid5(ns, "contractor:" + contractor["id"]): contractor["id"]
        for contractor in dataset["contractors"]
    }


def _lead_for(example: dict) -> LeadProfile:
    return helpers.build_lead(example["id"], example["request"])


def _manual_candidate(
    performer_profile_id: uuid.UUID,
    name: str,
    capabilities: dict,
) -> CandidateProfile:
    cases: list[CaseRef] = []
    return CandidateProfile(
        performer_profile_id=performer_profile_id,
        mentor_mentee_link_id=None,
        name=name,
        capabilities=capabilities,
        cases=cases,
        verified=False,
        search_text="",
        capabilities_digest="",
    )


def _zero_timings(result) -> None:
    for stage in result.run.stages:
        stage.ms = 0.0


async def test_precision_at_1(engine, candidates, dataset) -> None:
    """The golden top-1 matches ``relevant_demo_ids[0]`` for >= 8/10 examples."""
    uuid_to_demo = _uuid_to_demo(dataset)
    hits = 0
    for example in helpers.golden_examples():
        lead = _lead_for(example)
        result = await engine.rank(lead, candidates, top_n=TOP_N)
        top = result.candidates[0]
        top_demo = uuid_to_demo.get(top.performer_profile_id)
        expected = example["relevant_demo_ids"][0]
        if top_demo == expected:
            hits += 1
        else:
            top3_demos = [
                uuid_to_demo.get(candidate.performer_profile_id)
                for candidate in result.candidates[:3]
            ]
            dominating = max(top.components, key=lambda component: component.contribution)
            assert expected in top3_demos, (
                f"{example['id']}: релевантный {expected} не на первом месте; "
                f"топ-1 {top_demo} перетянул компонент «{dominating.key}» "
                f"(contribution={dominating.contribution:.3f})"
            )
    assert hits >= TARGET_PRECISION_AT_1, f"precision@1 = {hits}/{len(helpers.golden_examples())}"


async def test_ndcg_at_3(engine, candidates, dataset) -> None:
    """Average nDCG@3 across the golden set is >= 0.7."""
    uuid_to_demo = _uuid_to_demo(dataset)
    ndcg_values: list[float] = []
    for example in helpers.golden_examples():
        lead = _lead_for(example)
        result = await engine.rank(lead, candidates, top_n=TOP_N)
        relevant = example["relevant_demo_ids"][0]
        position = 0
        for index, candidate in enumerate(result.candidates[:3], start=1):
            if uuid_to_demo.get(candidate.performer_profile_id) == relevant:
                position = index
                break
        dcg = 1.0 / math.log2(position + 1) if position else 0.0
        ndcg_values.append(dcg)  # IDCG@3 == 1 (релевантный на первом месте)
    average = sum(ndcg_values) / len(ndcg_values)
    assert average >= TARGET_NDCG_AT_3, f"nDCG@3 = {average:.3f}"


async def test_explainability(engine, candidates) -> None:
    """Every ranked candidate is explainable and rationale numbers are sourced."""
    for example in helpers.golden_examples():
        lead = _lead_for(example)
        result = await engine.rank(lead, candidates, top_n=TOP_N)
        assert not any(
            "rationale numbers sourced" in failed for failed in result.run.self_check.failed
        )
        for candidate in result.candidates:
            assert candidate.components, f"{example['id']}: пустой список components"
            assert candidate.pros, f"{example['id']}: пустой список pros"
            has_evidence = bool(candidate.evidence_case_ids)
            has_case_warning = any("кейс" in warning for warning in candidate.warnings)
            assert has_evidence or has_case_warning, (
                f"{example['id']}: нет evidence_case_ids и нет warning про кейс"
            )


async def test_budget_filter(engine, dataset) -> None:
    """A candidate whose minimum budget exceeds the lead's is rejected."""
    lead = _lead_for(helpers.golden_examples()[0])  # budget = 300000
    ns = uuid.NAMESPACE_URL
    expensive = _manual_candidate(
        uuid.uuid5(ns, "contractor:EXPENSIVE"),
        "Дорогой исполнитель",
        {"pricing": {"minimum_full_project_budget_rub": 400_000}},
    )
    affordable = _manual_candidate(
        uuid.uuid5(ns, "contractor:AFFORDABLE"),
        "Доступный исполнитель",
        {"pricing": {"minimum_full_project_budget_rub": 200_000}},
    )
    result = await engine.rank(lead, [expensive, affordable], top_n=TOP_N)

    rejected_by_id = {rejected.performer_profile_id: rejected for rejected in result.rejected}
    assert expensive.performer_profile_id in rejected_by_id, "дорогой кандидат не отклонён"
    rejection = rejected_by_id[expensive.performer_profile_id]
    assert rejection.filter_code == "budget_below_minimum"
    assert rejection.would_score is not None
    candidate_ids = {candidate.performer_profile_id for candidate in result.candidates}
    assert expensive.performer_profile_id not in candidate_ids


async def test_determinism(engine, candidates) -> None:
    """Two runs on identical input produce byte-identical stable JSON."""
    lead = _lead_for(helpers.golden_examples()[0])
    result1 = await engine.rank(lead, candidates, top_n=TOP_N)
    result2 = await engine.rank(lead, candidates, top_n=TOP_N)
    _zero_timings(result1)
    _zero_timings(result2)
    assert stable_json(result1) == stable_json(result2)


async def test_partial_data(engine) -> None:
    """An empty candidate is scored in range, warned, and deterministic."""
    lead = _lead_for(helpers.golden_examples()[0])
    partial = _manual_candidate(
        uuid.uuid5(uuid.NAMESPACE_URL, "contractor:EMPTY"),
        "Пустой профиль",
        {},
    )
    result1 = await engine.rank(lead, [partial], top_n=TOP_N)
    candidate = result1.candidates[0]
    assert 0.0 <= candidate.score <= 1.0
    assert candidate.warnings, "ожидались warnings для кандидата без данных"

    result2 = await engine.rank(lead, [partial], top_n=TOP_N)
    _zero_timings(result1)
    _zero_timings(result2)
    assert stable_json(result1) == stable_json(result2)
