"""LLM rationale rewrite: facts-only, whitelist-validated, template fallback.

Every HTTP call is mocked with ``httpx.MockTransport``; no database and no real
network are involved. The writer may only restate already-computed facts and can
never change scores, ranks, components, warnings, pros/cons or counterfactuals.
"""

from __future__ import annotations

import json
import re

import httpx
import pytest

from app.core.llm import GigaChatClient
from app.modules.matching.domain.ports import lead_snapshot_hash
from app.modules.matching.infra.engine import RuleHybridEngine
from app.modules.matching.infra.explainer import Explainer, allowed_numbers
from app.modules.matching.infra.llm.explain import (
    MAX_RATIONALE_CHARS,
    PROMPT_VERSION,
    LlmRationaleWriter,
    validate_rationales,
)
from tests import helpers

MODEL = "sber/gigachat-4-37b-a3"
API_URL = "https://polza.ai/api/v1"
TOP_N = 5


def _client(handler) -> GigaChatClient:
    return GigaChatClient(
        api_key="test-key",
        api_url=API_URL,
        model=MODEL,
        transport=httpx.MockTransport(handler),
    )


def _completion(content: str) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"role": "assistant", "content": content}}],
            "usage": {"total_tokens": 42},
        },
    )


def _lead():
    example = helpers.golden_examples()[0]
    return helpers.build_lead(example["id"], example["request"])


def _detail_with_number(item) -> str:
    for component in item.components:
        for detail in component.details:
            if any(char.isdigit() for char in detail):
                return detail
    return item.components[0].details[0]


def _rationale_for(item) -> str:
    return "Подходит: " + _detail_with_number(item)


def _answer(items, overrides: dict[int, str] | None = None) -> str:
    overrides = overrides or {}
    entries = [
        {"rank": item.rank, "rationale": overrides.get(item.rank, _rationale_for(item))}
        for item in items
    ]
    return json.dumps(entries, ensure_ascii=False)


async def _baseline(candidates):
    return await RuleHybridEngine().rank(_lead(), candidates, top_n=TOP_N)


@pytest.mark.asyncio
async def test_llm_rationale_replaces_template(candidates) -> None:
    baseline = await _baseline(candidates)
    answer = _answer(baseline.candidates)
    engine = RuleHybridEngine(
        rationale_writer=LlmRationaleWriter(_client(lambda request: _completion(answer)), MODEL)
    )

    result = await engine.rank(_lead(), candidates, top_n=TOP_N)

    assert all(item.meta["rationale_source"] == "llm" for item in result.candidates)
    assert result.run.explain["source"] == "llm"
    assert result.run.explain["rewritten"] == len(result.candidates)
    assert result.run.self_check.failed == []


@pytest.mark.asyncio
async def test_hallucinated_number_falls_back_for_that_candidate(candidates) -> None:
    baseline = await _baseline(candidates)
    bad_rank = baseline.candidates[0].rank
    answer = _answer(baseline.candidates, {bad_rank: "экономия 999 часов"})
    engine = RuleHybridEngine(
        rationale_writer=LlmRationaleWriter(_client(lambda request: _completion(answer)), MODEL)
    )

    result = await engine.rank(_lead(), candidates, top_n=TOP_N)

    bad = next(item for item in result.candidates if item.rank == bad_rank)
    expected = Explainer().rationale(bad.components, bad.score, bad.warnings)
    assert bad.meta["rationale_source"] == "template"
    assert bad.rationale == expected
    assert "999" not in bad.rationale
    assert all(
        item.meta["rationale_source"] == "llm"
        for item in result.candidates
        if item.rank != bad_rank
    )
    assert result.run.explain["source"] == "partial"
    assert {"rank": bad_rank, "reason": "number_not_in_source"} in result.run.explain["dropped"]
    assert result.run.self_check.failed == []


@pytest.mark.asyncio
async def test_unknown_and_duplicate_ranks_are_ignored(candidates) -> None:
    baseline = await _baseline(candidates)
    items = baseline.candidates
    entries = json.loads(_answer(items))
    entries.append({"rank": 99, "rationale": "несуществующий ранг"})
    entries.append({"rank": items[0].rank, "rationale": "Ещё: " + _detail_with_number(items[0])})
    answer = json.dumps(entries, ensure_ascii=False)
    engine = RuleHybridEngine(
        rationale_writer=LlmRationaleWriter(_client(lambda request: _completion(answer)), MODEL)
    )

    result = await engine.rank(_lead(), candidates, top_n=TOP_N)

    dropped = result.run.explain["dropped"]
    assert {"rank": 99, "reason": "unknown_rank"} in dropped
    assert {"rank": items[0].rank, "reason": "duplicate_rank"} in dropped
    assert all(item.meta["rationale_source"] == "llm" for item in result.candidates)
    assert result.run.self_check.failed == []


@pytest.mark.asyncio
async def test_long_rationale_is_truncated(candidates) -> None:
    baseline = await _baseline(candidates)
    long_text = "Кандидат хорошо подходит по фактам " * 30
    assert len(long_text) > MAX_RATIONALE_CHARS
    answer = _answer(baseline.candidates, {baseline.candidates[0].rank: long_text})
    engine = RuleHybridEngine(
        rationale_writer=LlmRationaleWriter(_client(lambda request: _completion(answer)), MODEL)
    )

    result = await engine.rank(_lead(), candidates, top_n=TOP_N)

    long_item = next(
        item for item in result.candidates if item.rank == baseline.candidates[0].rank
    )
    assert len(long_item.rationale) <= MAX_RATIONALE_CHARS
    assert result.run.explain["source"] == "llm"


@pytest.mark.asyncio
async def test_single_batched_http_call_per_run(candidates) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _completion("[]")

    engine = RuleHybridEngine(
        rationale_writer=LlmRationaleWriter(_client(handler), MODEL)
    )

    result = await engine.rank(_lead(), candidates, top_n=TOP_N)

    assert len(result.candidates) == TOP_N
    assert calls == 1


@pytest.mark.asyncio
async def test_gateway_error_keeps_templates(candidates) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    engine = RuleHybridEngine(
        rationale_writer=LlmRationaleWriter(_client(handler), MODEL)
    )
    baseline = await _baseline(candidates)

    result = await engine.rank(_lead(), candidates, top_n=TOP_N)

    assert all(item.meta["rationale_source"] == "template" for item in result.candidates)
    assert result.run.explain["source"] == "template"
    assert result.run.explain["dropped"][0]["reason"] == "llm_unavailable"
    assert [item.rationale for item in result.candidates] == [
        item.rationale for item in baseline.candidates
    ]
    assert result.run.self_check.failed == []


@pytest.mark.asyncio
async def test_llm_cannot_change_scores(candidates) -> None:
    baseline = await _baseline(candidates)
    answer = _answer(baseline.candidates)
    engine = RuleHybridEngine(
        rationale_writer=LlmRationaleWriter(_client(lambda request: _completion(answer)), MODEL)
    )

    result = await engine.rank(_lead(), candidates, top_n=TOP_N)

    assert len(result.candidates) == len(baseline.candidates)
    for llm_item, base_item in zip(result.candidates, baseline.candidates, strict=True):
        assert llm_item.score == base_item.score
        assert llm_item.fit == base_item.fit
        assert llm_item.band == base_item.band
        assert llm_item.confidence == base_item.confidence
        assert llm_item.rank == base_item.rank
        assert llm_item.warnings == base_item.warnings
        assert llm_item.pros == base_item.pros
        assert llm_item.cons == base_item.cons
        assert llm_item.counterfactuals == base_item.counterfactuals
        assert [
            (component.raw, component.contribution) for component in llm_item.components
        ] == [(component.raw, component.contribution) for component in base_item.components]
        assert llm_item.rationale != base_item.rationale
        assert llm_item.meta["rationale_source"] == "llm"
        assert base_item.meta["rationale_source"] == "template"
        assert {
            key: value for key, value in llm_item.meta.items() if key != "rationale_source"
        } == {key: value for key, value in base_item.meta.items() if key != "rationale_source"}


@pytest.mark.asyncio
async def test_allowed_numbers_mirror_self_check(candidates) -> None:
    baseline = await _baseline(candidates)
    item = baseline.candidates[0]
    detail = _detail_with_number(item)
    assert set(re.findall(r"\d+", detail)) <= allowed_numbers(item)

    accepted = validate_rationales([{"rank": item.rank, "rationale": detail}], [item])
    assert item.rank in accepted.rationales

    rejected = validate_rationales(
        [{"rank": item.rank, "rationale": detail + " 999"}], [item]
    )
    assert rejected.rationales == {}
    assert rejected.dropped == [{"rank": item.rank, "reason": "number_not_in_source"}]


@pytest.mark.asyncio
async def test_no_writer_means_no_http_and_template_metadata(candidates) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no HTTP call expected without a writer")

    engine = RuleHybridEngine()

    result = await engine.rank(_lead(), candidates, top_n=TOP_N)

    assert result.run.explain == {
        "source": "template",
        "model": "",
        "rewritten": 0,
        "dropped": [],
    }
    assert all(item.meta["rationale_source"] == "template" for item in result.candidates)


@pytest.mark.asyncio
async def test_snapshot_hash_reflects_missing_key(candidates) -> None:
    """Флаг без ключа не должен выдавать себя за LLM.

    Иначе ключ, добавленный позже, не изменит lead_snapshot_hash и API вернёт
    ранее сохранённый шаблонный прогон из кэша идемпотентности.
    """
    writer = LlmRationaleWriter(
        GigaChatClient(api_key=None, api_url=API_URL, model=MODEL), MODEL
    )
    engine = RuleHybridEngine(rationale_writer=writer)
    lead = _lead()

    result = await engine.rank(lead, candidates, top_n=TOP_N)

    assert writer.available is False
    assert writer.source_token == "template"
    # Ключ появился → токен с моделью, поэтому давние записи с 'llm' не совпадут
    # и прогон пересчитается с реальными обоснованиями.
    assert _client(lambda request: _completion("[]")).api_key is not None
    ready = LlmRationaleWriter(_client(lambda request: _completion("[]")), MODEL)
    assert ready.source_token == f"llm:{MODEL}:{PROMPT_VERSION}"
    assert result.run.explain["source"] == "template"
    assert result.run.lead_snapshot_hash == lead_snapshot_hash(
        lead, engine.dataset_version, "balanced", explain_source="template"
    )
    assert result.run.lead_snapshot_hash != lead_snapshot_hash(
        lead, engine.dataset_version, "balanced", explain_source="llm"
    )


@pytest.mark.asyncio
async def test_empty_answer_is_retried_once_then_reported(candidates) -> None:
    """Пустая строка = reasoning съел max_tokens: один повтор, потом честная причина."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content)["max_tokens"])
        return _completion("")

    engine = RuleHybridEngine(
        rationale_writer=LlmRationaleWriter(_client(handler), MODEL)
    )

    result = await engine.rank(_lead(), candidates, top_n=TOP_N)

    assert len(calls) == 2
    assert calls[1] > calls[0]
    assert result.run.explain["source"] == "template"
    assert result.run.explain["dropped"] == [{"rank": None, "reason": "empty_answer"}]
