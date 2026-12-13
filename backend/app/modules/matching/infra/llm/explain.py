"""Optional LLM rationale rewrite.

The writer may only restate facts the engine already computed. It makes exactly
one batched request per matching run, validates every digit against the same
whitelist the self-check uses, and falls back to the deterministic templates on
any failure. It cannot affect scores, ranks, components, warnings, pros/cons or
counterfactuals — it only replaces ``RankedCandidate.rationale`` text.
"""

from __future__ import annotations

import json

from app.core.llm import GigaChatClient
from app.modules.matching.domain.ports import RankedCandidate, RationaleRewrite
from app.modules.matching.infra.explainer import (
    NUMBERS_RE,
    allowed_numbers,
    rationale_facts,
)

PROMPT_VERSION = "rationale-v1"
MAX_RATIONALE_CHARS = 600
_MAX_TOKENS = 2500


def explain_prompt(candidates: list[RankedCandidate]) -> str:
    """One deterministic prompt containing only already-computed facts."""
    facts = json.dumps(
        [rationale_facts(candidate) for candidate in candidates],
        ensure_ascii=False,
        sort_keys=True,
    )
    return (
        "Ты — редактор объяснений, а не оценщик. Для каждого кандидата перепиши\n"
        "обоснование подбора на русском языке, используя только перечисленные факты.\n\n"
        "Факты (JSON):\n"
        f"{facts}\n\n"
        "Правила:\n"
        "- Пиши по-русски, 1–3 предложения на кандидата.\n"
        "- Используй только факты из списка: details, share_pct, pros, cons, warnings.\n"
        "- Не добавляй ни одного числа, которого нет в details или share_pct.\n"
        "- Никаких обещаний, новых технологий и советов сверх данных фактов.\n"
        "- Не более 600 символов на кандидата.\n"
        "- Если сказать нечего — верни для этого rank пустую строку.\n"
        "- Ответ — строго JSON без пояснений и markdown, ровно такой схемы:\n"
        '[{"rank": <int>, "rationale": "<text>"}]\n\n'
        "Напоминание: выдумывать числа или факты запрещено.\n"
    )


def parse_rationales(answer: str) -> list[dict] | None:
    """Tolerant JSON-array extraction, mirroring ``_json_array`` in giga.py."""
    start = answer.find("[")
    end = answer.rfind("]")
    if start == -1 or end <= start:
        return None
    try:
        raw = json.loads(answer[start : end + 1])
    except json.JSONDecodeError:
        return None
    return raw if isinstance(raw, list) else None


def truncate(text: str, limit: int = MAX_RATIONALE_CHARS) -> str:
    """Cut to ``limit`` chars, dropping a trailing partial word when possible."""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0].rstrip(" ,;:")
    return cut


def validate_rationales(
    entries: list[dict], candidates: list[RankedCandidate]
) -> RationaleRewrite:
    """Keep only rationales for real ranks whose digits are already in source."""
    by_rank = {candidate.rank: candidate for candidate in candidates}
    rationales: dict[int, str] = {}
    dropped: list[dict] = []
    for entry in entries:
        if not isinstance(entry, dict):
            dropped.append({"rank": None, "reason": "unknown_rank"})
            continue
        rank = entry.get("rank")
        if isinstance(rank, bool) or not isinstance(rank, int):
            dropped.append({"rank": None, "reason": "unknown_rank"})
            continue
        candidate = by_rank.get(rank)
        if candidate is None:
            dropped.append({"rank": rank, "reason": "unknown_rank"})
            continue
        if rank in rationales:
            dropped.append({"rank": rank, "reason": "duplicate_rank"})
            continue
        text = entry.get("rationale")
        if not isinstance(text, str) or not text.strip():
            dropped.append({"rank": rank, "reason": "empty"})
            continue
        text = truncate(text.strip())
        if not text:
            dropped.append({"rank": rank, "reason": "empty"})
            continue
        if not set(NUMBERS_RE.findall(text)) <= allowed_numbers(candidate):
            dropped.append({"rank": rank, "reason": "number_not_in_source"})
            continue
        rationales[rank] = text
    if len(rationales) == len(candidates):
        source = "llm"
    elif rationales:
        source = "partial"
    else:
        source = "template"
    return RationaleRewrite(rationales=rationales, source=source, dropped=dropped)


class LlmRationaleWriter:
    """Batched, validated rationale rewrite with a template fallback."""

    def __init__(self, client: GigaChatClient, model: str) -> None:
        self.client = client
        self.model = model

    @property
    def available(self) -> bool:
        """Ключ есть — запрос реально уйдёт; иначе обоснования останутся шаблонными."""
        return bool(self.client.api_key)

    @property
    def source_token(self) -> str:
        """Метка для lead_snapshot_hash: модель входит, чтобы её смена не вернула кэш."""
        return f"llm:{self.model}" if self.available else "template"

    async def rewrite(self, candidates: list[RankedCandidate]) -> RationaleRewrite:
        if not candidates:
            return RationaleRewrite()
        answer = await self.client.complete(
            explain_prompt(candidates), max_tokens=_MAX_TOKENS
        )
        if answer is None:
            return RationaleRewrite(
                source="template",
                model=self.model,
                dropped=[{"rank": None, "reason": "llm_unavailable"}],
            )
        entries = parse_rationales(answer)
        if entries is None:
            return RationaleRewrite(
                source="template",
                model=self.model,
                dropped=[{"rank": None, "reason": "bad_json"}],
            )
        result = validate_rationales(entries, candidates)
        result.model = self.model
        if not result.rationales:
            result.source = "template"
        return result
