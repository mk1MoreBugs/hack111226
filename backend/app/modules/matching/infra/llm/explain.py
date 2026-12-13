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

PROMPT_VERSION = "rationale-v3"
MAX_RATIONALE_CHARS = 600
# Модель сначала тратит бюджет на reasoning: на 2500 токенов ответ приходил
# пустой строкой, JSON появлялся только после 6000. Платим за фактические
# токены, поэтому запас не удорожает прогон.
_MAX_TOKENS = 8000
# Пустой ответ приходит нестабильно: reasoning иногда съедает весь бюджет.
# Один повтор с удвоенным лимитом дешевле, чем потерять обоснования целиком.
_RETRY_MAX_TOKENS = 16000


def explain_source_token(model: str, available: bool) -> str:
    """Единый токен для lead_snapshot_hash в сервисе и в движке.

    Модель и версия промпта входят в токен: их смена обязана пересчитать прогон,
    иначе API вернёт сохранённый текст, посчитанный по старым правилам.
    """
    return f"llm:{model}:{PROMPT_VERSION}" if available else "template"


def explain_prompt(candidates: list[RankedCandidate]) -> str:
    """One deterministic prompt containing only already-computed facts."""
    facts = json.dumps(
        [rationale_facts(candidate) for candidate in candidates],
        ensure_ascii=False,
        sort_keys=True,
    )
    return (
        "Ты — редактор, который объясняет заказчику (не инженеру), почему исполнитель\n"
        "попал в подборку. Перепиши обоснование для каждого кандидата по-русски.\n\n"
        "Факты (JSON):\n"
        f"{facts}\n\n"
        "Как писать:\n"
        "- 1–2 предложения живым деловым языком, до 350 символов.\n"
        "- Начни с пользы для этой задачи, а не с перечисления признаков.\n"
        "- Возьми 2–3 самых сильных факта; не сваливай всё через запятую.\n"
        "- Не копируй details дословно и не называй внутренние компоненты,\n"
        "  веса и «вклад»: заказчику это ни о чём не говорит.\n"
        "- Никаких десятичных дробей вида 0.33 и множителей вида ×7.\n"
        "- Числа бери только из фактов: суммы, даты, сроки, проценты.\n"
        "- Если есть важная оговорка (cons или warnings) — одно короткое\n"
        "  предложение о ней в конце.\n"
        "- Никаких обещаний, советов и фактов сверх списка.\n"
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
        """Метка для lead_snapshot_hash: модель и версия промпта входят в неё."""
        return explain_source_token(self.model, self.available)

    async def rewrite(self, candidates: list[RankedCandidate]) -> RationaleRewrite:
        if not candidates:
            return RationaleRewrite()
        prompt = explain_prompt(candidates)
        answer = await self.client.complete(prompt, max_tokens=_MAX_TOKENS)
        if answer == "":
            answer = await self.client.complete(prompt, max_tokens=_RETRY_MAX_TOKENS)
        if answer is None:
            return RationaleRewrite(
                source="template",
                model=self.model,
                dropped=[{"rank": None, "reason": "llm_unavailable"}],
            )
        if not answer:
            # Пустая строка = reasoning съел весь бюджет max_tokens: это не битый JSON.
            return RationaleRewrite(
                source="template",
                model=self.model,
                dropped=[{"rank": None, "reason": "empty_answer"}],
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
