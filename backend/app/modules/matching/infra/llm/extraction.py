"""LLM fact extraction for a lead: closed dictionaries plus verbatim source spans.

The model never produces scores. It may only copy facts that are literally
present in the lead text; every accepted fact carries a ``source_span`` that
the enricher re-checks against the text, and the value itself must sit inside
that span (a real-looking span cannot be borrowed for an unrelated value).
Any failure — no key, HTTP error, non-2xx, bad JSON, invalid claims — degrades
to the deterministic rule enricher with an explicit ``source`` label.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace

from app.core.llm import GigaChatClient
from app.core.serialization import sha256_hex
from app.modules.matching.domain.ports import (
    LeadEnricherPort,
    LeadEnrichment,
    LeadProfile,
)
from app.modules.matching.infra import data
from app.modules.matching.infra.normalizer import prepare_text

PROMPT_VERSION = "lead-extract-v1"
_TEXT_LIMIT = 4000  # chars of lead text sent to the model
_MAX_TOKENS = 1200
_MAX_SPAN_CHARS = 200
_MIN_SPAN_CHARS = 3
_MAX_DEADLINE_DAYS = 365


class ExtractionCache:
    """Bounded in-process cache of validated extractions.

    It is process-local and is not shared between workers. That is safe because
    an entry is a pure function of (text, prompt version, model): identical
    inputs always produce the same validated facts.
    """

    def __init__(self, max_entries: int = 256) -> None:
        self._max_entries = max_entries
        self._items: dict[str, LeadEnrichment] = {}

    def get(self, key: str) -> LeadEnrichment | None:
        return self._items.get(key)

    def put(self, key: str, value: LeadEnrichment) -> None:
        if len(self._items) >= self._max_entries:
            del self._items[next(iter(self._items))]
        self._items[key] = value


def lead_text(lead: LeadProfile) -> str:
    """The facts-bearing text sent to the model: title, pain and draft TZ."""
    draft_tz = str(lead.diagnostic_profile.get("draft_tz") or "")
    text = " ".join([lead.title, lead.pain, draft_tz]).strip()
    return text[:_TEXT_LIMIT]


def cache_key(text: str, model: str) -> str:
    return sha256_hex(prepare_text(text), PROMPT_VERSION, model)


def extraction_prompt(text: str) -> str:
    """Deterministic extraction prompt over the canonical closed dictionaries."""
    systems = ", ".join(sorted(data.SYSTEM_CLASSES))
    industries = ", ".join(sorted(data.INDUSTRY_SYNONYMS))
    return (
        "Ты — извлекатель фактов, а не оценщик. Из текста лида выпиши только те\n"
        "факты, которые в нём буквально присутствуют. Не делай выводов, не\n"
        "придумывай значения и не выставляй оценки.\n\n"
        f"Допустимые системы (только из этого закрытого списка): {systems}.\n"
        f"Допустимые отрасли (только из этого закрытого списка): {industries}.\n\n"
        "Текст лида:\n"
        f'"""\n{text}\n"""\n\n'
        "Верни строгий JSON без пояснений и markdown, ровно такой схемы:\n"
        "{\n"
        '  "systems": [{"value": "<система из списка>", '
        '"source_span": "<точная подстрока текста>"}],\n'
        '  "industry": {"value": "<отрасль из списка>", '
        '"source_span": "<точная подстрока текста>"},\n'
        '  "deadline_days": {"value": <целое число дней>, '
        '"source_span": "<точная подстрока текста>"}\n'
        "}\n\n"
        "Правила:\n"
        "- source_span обязан быть точной подстрокой текста лида, скопированной "
        "дословно.\n"
        "- systems и industry бери только из закрытых списков выше; если факта нет, "
        "не добавляй его.\n"
        "- deadline_days — целое число дней: только явные числа из текста; "
        "формулировки со временем (день/неделя/месяц) переводи в дни, лишь если "
        "из span однозначно следует число.\n"
        "- Лучше пропустить факт, чем угадать. Пустые поля можно опустить.\n"
    )


def parse_claims(answer: str) -> dict | None:
    """Tolerant JSON-object extraction, mirroring ``_json_array`` in giga.py."""
    start = answer.find("{")
    end = answer.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        raw = json.loads(answer[start : end + 1])
    except json.JSONDecodeError:
        return None
    return raw if isinstance(raw, dict) else None


def validate_claims(
    claims: dict, text: str
) -> tuple[list[str], str, int | None, list[dict]]:
    """Keep only facts backed by a verbatim span and a closed dictionary.

    Returns ``(systems, industry, deadline_days, dropped)``. A claim survives
    only when its ``source_span`` is a literal substring of the lead text AND
    the claimed value is itself inside that span, so a real-looking span cannot
    be borrowed to smuggle an unrelated value in. Dropped entries are
    JSON-serialisable records: ``field``, optional ``value`` and ``reason``.
    """
    normalized = prepare_text(text)
    systems, dropped = _systems_claims(claims.get("systems"), normalized)
    industry, industry_drop = _industry_claim(claims.get("industry"), normalized)
    deadline, deadline_drop = _deadline_claim(claims.get("deadline_days"), normalized)
    dropped.extend(record for record in (industry_drop, deadline_drop) if record is not None)
    return systems, industry, deadline, dropped


def _span_ok(span: object, normalized_text: str) -> bool:
    if not isinstance(span, str):
        return False
    normalized = prepare_text(span)
    if not _MIN_SPAN_CHARS <= len(normalized) <= _MAX_SPAN_CHARS:
        return False
    return normalized in normalized_text


def _has_word(haystack: str, needle: str) -> bool:
    """Whole-token match: ``crm`` must not match inside ``amocrm``."""
    if not needle:
        return False
    pattern = rf"(?<![0-9a-zа-я]){re.escape(needle)}(?![0-9a-zа-я])"
    return re.search(pattern, haystack) is not None


def _contains_system(span: str, canon: str) -> bool:
    spellings = data.KNOWN_SYSTEMS.get(canon, (canon,))
    return any(_has_word(span, prepare_text(spelling)) for spelling in spellings)


def _contains_industry(span: str, canon: str) -> bool:
    """Morphology-tolerant check: a canonical name or its synonym must be in the span."""
    for spelling in (canon, *data.INDUSTRY_SYNONYMS.get(canon, ())):
        normalized = prepare_text(spelling)
        if not normalized:
            continue
        stem = normalized[:4]
        if len(stem) < 3:
            # Very short names ("hr") carry no usable stem: require the whole word.
            if _has_word(span, normalized):
                return True
            continue
        if _has_word(span, normalized) or stem in span:
            return True
    return False


def _contains_number(span: str, value: int) -> bool:
    """The digit run must stand alone: ``30`` must not match inside ``300000``."""
    return re.search(rf"(?<!\d){value}(?!\d)", span) is not None


def _systems_claims(raw: object, normalized_text: str) -> tuple[list[str], list[dict]]:
    systems: list[str] = []
    dropped: list[dict] = []
    for item in raw if isinstance(raw, list) else []:
        value = item.get("value") if isinstance(item, dict) else None
        raw_value = value if isinstance(value, str) else ""
        record = {"field": "systems", "value": raw_value}
        if not isinstance(value, str) or not data.is_known_system(value):
            dropped.append({**record, "reason": "unknown_system"})
            continue
        span = item.get("source_span")
        if not _span_ok(span, normalized_text):
            dropped.append({**record, "reason": "span_not_found"})
            continue
        canon = data.canonicalize_system(value)
        if not _contains_system(prepare_text(span), canon):
            dropped.append({**record, "reason": "value_not_in_span"})
            continue
        if canon not in systems:
            systems.append(canon)
    return systems, dropped


def _industry_claim(raw: object, normalized_text: str) -> tuple[str, dict | None]:
    if not isinstance(raw, dict):
        return "", None
    value = raw.get("value")
    if not isinstance(value, str) or not value.strip():
        return "", None
    canon = data.canonicalize_industry(value)
    if canon not in data.INDUSTRY_SYNONYMS:
        return "", {"field": "industry", "value": value, "reason": "unknown_industry"}
    span = raw.get("source_span")
    if not _span_ok(span, normalized_text):
        return "", {"field": "industry", "value": value, "reason": "span_not_found"}
    if not _contains_industry(prepare_text(span), canon):
        return "", {"field": "industry", "value": value, "reason": "value_not_in_span"}
    return canon, None


def _deadline_claim(raw: object, normalized_text: str) -> tuple[int | None, dict | None]:
    if not isinstance(raw, dict):
        return None, None
    value = raw.get("value")
    safe_value = value if isinstance(value, int) and not isinstance(value, bool) else str(value)
    if isinstance(value, bool) or not isinstance(value, int):
        return None, {"field": "deadline_days", "value": safe_value, "reason": "bad_number"}
    if not 1 <= value <= _MAX_DEADLINE_DAYS:
        return None, {"field": "deadline_days", "value": safe_value, "reason": "bad_number"}
    span = raw.get("source_span")
    if not _span_ok(span, normalized_text):
        return None, {"field": "deadline_days", "value": safe_value, "reason": "span_not_found"}
    if not _contains_number(prepare_text(span), value):
        return None, {
            "field": "deadline_days",
            "value": safe_value,
            "reason": "number_not_in_text",
        }
    return value, None


class RulesLeadEnricher:
    """Deterministic baseline: no extra facts are added."""

    async def enrich(self, lead: LeadProfile) -> LeadEnrichment:
        return LeadEnrichment(source="rules")


class LlmLeadEnricher:
    """Extract closed-dictionary facts, validating every claim against the text."""

    def __init__(
        self,
        client: GigaChatClient,
        cache: ExtractionCache,
        model: str,
        fallback: LeadEnricherPort | None = None,
    ) -> None:
        self.client = client
        self.cache = cache
        self.model = model
        self.fallback = fallback

    async def enrich(self, lead: LeadProfile) -> LeadEnrichment:
        text = lead_text(lead)
        if not prepare_text(text):
            return await self._fallback(lead, "empty_text")

        key = cache_key(text, self.model)
        cached = self.cache.get(key)
        if cached is not None:
            return replace(cached, source="cache", cache_hit=True)

        answer = await self.client.complete(extraction_prompt(text), max_tokens=_MAX_TOKENS)
        if answer is None:
            return await self._fallback(lead, "llm_unavailable")

        claims = parse_claims(answer)
        if claims is None:
            return await self._fallback(lead, "bad_json")

        systems, industry, deadline, dropped = validate_claims(claims, text)
        accepted = [f"system:{system}" for system in systems]
        if industry:
            accepted.append(f"industry:{industry}")
        if deadline is not None:
            accepted.append(f"deadline_days:{deadline}")
        enrichment = LeadEnrichment(
            systems=systems,
            industry=industry,
            deadline_days=deadline,
            source="llm",
            model=self.model,
            prompt_version=PROMPT_VERSION,
            cache_hit=False,
            accepted=accepted,
            dropped=dropped,
        )
        self.cache.put(key, enrichment)
        return enrichment

    async def _fallback(self, lead: LeadProfile, reason: str) -> LeadEnrichment:
        base = await self.fallback.enrich(lead) if self.fallback is not None else LeadEnrichment()
        return replace(
            base,
            source="rules",
            model=self.model,
            prompt_version=PROMPT_VERSION,
            cache_hit=False,
            dropped=[{"field": "lead", "reason": reason}],
        )
