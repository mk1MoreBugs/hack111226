"""LLM extraction: closed dictionaries, verbatim spans and rule fallback.

Every HTTP call is mocked with ``httpx.MockTransport``; no database and no real
network are involved. The model may only copy facts present in the lead text —
it never produces scores.
"""

from __future__ import annotations

import math

import httpx
import pytest

import app.modules.matching.infra.llm.extraction as extraction_module
from app.core.llm import GigaChatClient
from app.modules.matching.infra.engine import RuleHybridEngine, apply_enrichment
from app.modules.matching.infra.llm.extraction import (
    ExtractionCache,
    LlmLeadEnricher,
    RulesLeadEnricher,
    cache_key,
    lead_text,
)
from tests import helpers

MODEL = "sber/gigachat-4-37b-a3"
API_URL = "https://polza.ai/api/v1"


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


@pytest.mark.asyncio
async def test_accepted_systems_land_in_normalized_lead(candidates) -> None:
    answer = '{"systems": [{"value": "amoCRM", "source_span": "amoCRM"}]}'
    lead = helpers.build_lead(
        "llm-accepted", "Внедрить интеграцию с amoCRM для отдела продаж"
    )

    enricher = LlmLeadEnricher(
        _client(lambda request: _completion(answer)), ExtractionCache(), MODEL
    )
    enrichment = await enricher.enrich(lead)
    assert enrichment.source == "llm"
    assert enrichment.systems == ["amocrm"]
    assert enrichment.accepted == ["system:amocrm"]

    engine = RuleHybridEngine(
        enricher=LlmLeadEnricher(
            _client(lambda request: _completion(answer)), ExtractionCache(), MODEL
        )
    )
    result = await engine.rank(lead, candidates)
    assert result.run.extraction["source"] == "llm"
    enrich_stage = next(stage for stage in result.run.stages if stage.name == "enrich")
    assert enrich_stage.counts["systems"] >= 1


@pytest.mark.asyncio
async def test_unknown_system_is_dropped() -> None:
    answer = '{"systems": [{"value": "SAP", "source_span": "SAP"}]}'
    lead = helpers.build_lead("llm-unknown", "У нас внедрён SAP, нужна интеграция")
    enricher = LlmLeadEnricher(
        _client(lambda request: _completion(answer)), ExtractionCache(), MODEL
    )

    enrichment = await enricher.enrich(lead)
    assert enrichment.systems == []
    assert enrichment.dropped[0]["field"] == "systems"
    assert enrichment.dropped[0]["reason"] == "unknown_system"


@pytest.mark.asyncio
async def test_span_must_be_verbatim() -> None:
    answer = (
        '{"systems": [{"value": "amocrm", '
        '"source_span": "внедряли amoCRM и Битрикс24"}]}'
    )
    lead = helpers.build_lead("llm-span", "Нужен колл-центр для поддержки клиентов")
    enricher = LlmLeadEnricher(
        _client(lambda request: _completion(answer)), ExtractionCache(), MODEL
    )

    enrichment = await enricher.enrich(lead)
    assert enrichment.systems == []
    assert enrichment.dropped[0]["reason"] == "span_not_found"


@pytest.mark.asyncio
async def test_system_value_must_sit_inside_its_span() -> None:
    """A real-looking span must not be borrowed for a different system."""
    answer = (
        '{"systems": [{"value": "crm", "source_span": "внедряли amocrm"}, '
        '{"value": "amoCRM", "source_span": "решение"}]}'
    )
    lead = helpers.build_lead("llm-span-value", "Внедряли amoCRM, нужно решение")
    enricher = LlmLeadEnricher(
        _client(lambda request: _completion(answer)), ExtractionCache(), MODEL
    )

    enrichment = await enricher.enrich(lead)
    # `crm` is only a substring of `amocrm`, and `решение` says nothing about amoCRM.
    assert enrichment.systems == []
    assert [record["reason"] for record in enrichment.dropped] == [
        "value_not_in_span",
        "value_not_in_span",
    ]


@pytest.mark.asyncio
async def test_industry_value_must_sit_inside_its_span() -> None:
    answer = '{"industry": {"value": "финтех", "source_span": "бюджет проекта"}}'
    lead = helpers.build_lead("llm-industry-span", "Бюджет проекта 300000 рублей")
    enricher = LlmLeadEnricher(
        _client(lambda request: _completion(answer)), ExtractionCache(), MODEL
    )

    enrichment = await enricher.enrich(lead)
    assert enrichment.industry == ""
    assert enrichment.dropped[0]["reason"] == "value_not_in_span"


@pytest.mark.asyncio
async def test_deadline_digits_must_sit_inside_its_span() -> None:
    """`3` inside `300000` is not a deadline."""
    answer = '{"deadline_days": {"value": 3, "source_span": "300000 рублей"}}'
    lead = helpers.build_lead("llm-deadline-span", "Бюджет 300000 рублей")
    enricher = LlmLeadEnricher(
        _client(lambda request: _completion(answer)), ExtractionCache(), MODEL
    )

    enrichment = await enricher.enrich(lead)
    assert enrichment.deadline_days is None
    assert enrichment.dropped[0]["reason"] == "number_not_in_text"


@pytest.mark.asyncio
async def test_deadline_number_must_be_in_text() -> None:
    month_answer = '{"deadline_days": {"value": 30, "source_span": "за месяц"}}'
    month_lead = helpers.build_lead("llm-month", "Хотим запустить за месяц.")
    month_enricher = LlmLeadEnricher(
        _client(lambda request: _completion(month_answer)), ExtractionCache(), MODEL
    )

    month_enrichment = await month_enricher.enrich(month_lead)
    assert month_enrichment.deadline_days is None
    assert month_enrichment.dropped[0]["field"] == "deadline_days"
    assert month_enrichment.dropped[0]["reason"] == "number_not_in_text"

    day_answer = '{"deadline_days": {"value": 30, "source_span": "30 дней"}}'
    day_lead = helpers.build_lead("llm-days", "Внедрить решение за 30 дней.")
    day_enricher = LlmLeadEnricher(
        _client(lambda request: _completion(day_answer)), ExtractionCache(), MODEL
    )

    day_enrichment = await day_enricher.enrich(day_lead)
    assert day_enrichment.deadline_days == 30
    enriched = apply_enrichment(day_lead, day_enrichment)
    assert enriched.constraints["duration_days"] == 30


@pytest.mark.asyncio
async def test_bad_json_falls_back_to_rules() -> None:
    lead = helpers.build_lead("llm-bad-json", "Нужна автоматизация продаж")
    enricher = LlmLeadEnricher(
        _client(lambda request: _completion("не JSON")), ExtractionCache(), MODEL
    )

    enrichment = await enricher.enrich(lead)
    assert enrichment.source == "rules"
    assert enrichment.dropped[0]["reason"] == "bad_json"


@pytest.mark.asyncio
async def test_gateway_error_falls_back_to_rules(candidates) -> None:
    lead = helpers.build_lead("llm-gateway", "Внедрить интеграцию с amoCRM")
    error_enricher = LlmLeadEnricher(
        _client(lambda request: httpx.Response(500)), ExtractionCache(), MODEL
    )

    enrichment = await error_enricher.enrich(lead)
    assert enrichment.source == "rules"
    assert enrichment.dropped[0]["reason"] == "llm_unavailable"

    llm_engine = RuleHybridEngine(enricher=error_enricher)
    rules_engine = RuleHybridEngine(enricher=RulesLeadEnricher())
    llm_result = await llm_engine.rank(lead, candidates)
    rules_result = await rules_engine.rank(lead, candidates)
    assert [item.score for item in llm_result.candidates] == [
        item.score for item in rules_result.candidates
    ]


@pytest.mark.asyncio
async def test_cache_avoids_second_http_call() -> None:
    calls = 0
    answer = '{"systems": [{"value": "amoCRM", "source_span": "amoCRM"}]}'

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _completion(answer)

    lead = helpers.build_lead("llm-cache", "Внедрить интеграцию с amoCRM")
    enricher = LlmLeadEnricher(_client(handler), ExtractionCache(), MODEL)

    first = await enricher.enrich(lead)
    second = await enricher.enrich(lead)
    assert calls == 1
    assert first.source == "llm"
    assert second.source == "cache"
    assert second.cache_hit is True


@pytest.mark.asyncio
async def test_cache_key_depends_on_text_and_model(monkeypatch) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _completion("{}")

    enricher = LlmLeadEnricher(_client(handler), ExtractionCache(), MODEL)
    first_lead = helpers.build_lead("llm-key-a", "Внедрить amoCRM")
    second_lead = helpers.build_lead("llm-key-b", "Внедрить Битрикс24")

    await enricher.enrich(first_lead)
    await enricher.enrich(second_lead)
    assert calls == 2
    text = lead_text(first_lead)
    assert cache_key(text, "model-a") != cache_key(text, "model-b")
    # The prompt version is part of the key: a prompt change must not reuse answers.
    baseline = cache_key(text, MODEL)
    monkeypatch.setattr(extraction_module, "PROMPT_VERSION", "lead-extract-next")
    assert cache_key(text, MODEL) != baseline


@pytest.mark.asyncio
async def test_extraction_never_invents_score(candidates) -> None:
    answer = (
        '{"systems": [{"value": "amoCRM", "source_span": "amoCRM"}], '
        '"industry": {"value": "закупки", "source_span": "закупок"}, '
        '"deadline_days": {"value": 30, "source_span": "30 дней"}}'
    )
    lead = helpers.build_lead(
        "llm-no-score", "Внедрить amoCRM в отделе закупок за 30 дней."
    )
    engine = RuleHybridEngine(
        enricher=LlmLeadEnricher(
            _client(lambda request: _completion(answer)), ExtractionCache(), MODEL
        )
    )

    result = await engine.rank(lead, candidates)
    top = result.candidates[0]
    assert top.components
    for component in top.components:
        assert 0.0 <= component.raw <= 1.0
    total = sum(component.contribution for component in top.components)
    assert math.isclose(total, top.meta["_raw_score"], abs_tol=1e-6)
    assert math.isclose(total, top.score, abs_tol=0.005)
    assert set(result.run.extraction) == {
        "requested",
        "source",
        "model",
        "prompt_version",
        "cache_hit",
        "systems",
        "industry",
        "deadline_days",
        "accepted",
        "dropped",
    }
    assert not any("score" in key for key in result.run.extraction)
