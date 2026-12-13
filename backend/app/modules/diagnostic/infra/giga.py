"""Polza.ai: OpenAI-совместимый шлюз к LLM (модель GigaChat).

Один метод — один HTTP-запрос. Любой не-2xx ответ, отсутствие ключа или
неожиданная форма тела дают `None`: домен принимает решение о фолбэке сам.
"""

import asyncio
import json
import logging
from typing import Any

import httpx

from app.modules.diagnostic.domain.ports import (
    DiagnosticBrief,
    KpiSuggestion,
    TechnologySuggestion,
)
from app.modules.diagnostic.domain.prompts import (
    draft_tz_prompt,
    expected_effect_prompt,
    kpis_prompt,
    technologies_prompt,
)

logger = logging.getLogger(__name__)

_REQUEST_TIMEOUT_SECONDS = 30.0
_MAX_DRAFT_TZ_CHARS = 4000
_MAX_TECHNOLOGIES = 3
_MAX_NAME_CHARS = 120
_MAX_WHY_CHARS = 400
_MAX_KPIS = 4
_MAX_KPI_NAME_CHARS = 80
_MAX_EXPECTED_EFFECT_CHARS = 1200

# GigaChat-4 сначала пишет `reasoning` и только потом `content`. При маленьком
# max_tokens весь бюджет уходит на размышления, content приходит пустым, поэтому
# бюджет большой, а неудачный ответ повторяем с удвоенным лимитом.
_DRAFT_TZ_MAX_TOKENS = 3000
_TECHNOLOGIES_MAX_TOKENS = 4000
_KPIS_MAX_TOKENS = 4000
_EFFECT_MAX_TOKENS = 2500
_MAX_ATTEMPTS = 2
# Пауза перед повтором: шлюз отвечает 429 при частых последовательных запросах.
_RETRY_DELAY_SECONDS = 1.5


class GigaChatClient:
    """Один запрос к `/chat/completions`: промпт внутрь, текст ответа наружу."""

    def __init__(
        self,
        api_key: str | None,
        api_url: str,
        model: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.api_url = api_url.rstrip("/")
        self.model = model
        # Транспорт подменяется только в тестах: реальный запрос идёт по сети.
        self.transport = transport

    async def complete(self, prompt: str, *, max_tokens: int = 800) -> str | None:
        if not self.api_key:
            return None
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "max_tokens": max_tokens,
        }
        try:
            async with httpx.AsyncClient(
                timeout=_REQUEST_TIMEOUT_SECONDS, transport=self.transport
            ) as client:
                response = await client.post(
                    f"{self.api_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json=payload,
                )
        except httpx.HTTPError as exc:
            logger.warning("GigaChat request failed: %s", exc)
            return None
        if not response.is_success:
            logger.warning("GigaChat responded with %s", response.status_code)
            return None
        content = _message_content(response)
        if content is None:
            return None
        # Пустая строка = бюджет max_tokens ушёл на reasoning: вызывающая сторона
        # может повторить запрос, в отличие от `None` (отказ шлюза).
        return content.strip()


def _message_content(response: httpx.Response) -> str | None:
    try:
        data = response.json()
        content = data["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        logger.warning("GigaChat response has an unexpected shape")
        return None
    return content if isinstance(content, str) else None


class GigaChatDiagnosticSummarizer:
    """Суммаризация диагностики: ТЗ, технологии, KPI и эффект четырьмя запросами."""

    def __init__(self, client: GigaChatClient) -> None:
        self.client = client

    async def draft_tz(self, brief: DiagnosticBrief) -> str | None:
        text = await self._complete(draft_tz_prompt(brief), _DRAFT_TZ_MAX_TOKENS)
        return text[:_MAX_DRAFT_TZ_CHARS] if text else None

    async def recommend_technologies(
        self, brief: DiagnosticBrief
    ) -> list[TechnologySuggestion] | None:
        prompt = technologies_prompt(brief)
        for attempt in range(_MAX_ATTEMPTS):
            await _pause_before_retry(attempt)
            text = await self.client.complete(
                prompt, max_tokens=_TECHNOLOGIES_MAX_TOKENS * (attempt + 1)
            )
            if text is None:
                return None
            suggestions = _parse_technologies(text)
            if suggestions:
                return suggestions
        return None

    async def recommend_kpis(self, brief: DiagnosticBrief) -> list[KpiSuggestion] | None:
        prompt = kpis_prompt(brief)
        for attempt in range(_MAX_ATTEMPTS):
            await _pause_before_retry(attempt)
            text = await self.client.complete(
                prompt, max_tokens=_KPIS_MAX_TOKENS * (attempt + 1)
            )
            if text is None:
                return None
            kpis = _parse_kpis(text)
            if kpis:
                return kpis
        return None

    async def expected_effect(self, brief: DiagnosticBrief) -> str | None:
        text = await self._complete(expected_effect_prompt(brief), _EFFECT_MAX_TOKENS)
        return text[:_MAX_EXPECTED_EFFECT_CHARS] if text else None

    async def _complete(self, prompt: str, max_tokens: int) -> str | None:
        """Пустой content = бюджет ушёл на reasoning: повторяем с удвоенным лимитом."""
        for attempt in range(_MAX_ATTEMPTS):
            await _pause_before_retry(attempt)
            text = await self.client.complete(prompt, max_tokens=max_tokens * (attempt + 1))
            if text is None:
                return None
            if text:
                return text
        return None


async def _pause_before_retry(attempt: int) -> None:
    if attempt > 0:
        await asyncio.sleep(_RETRY_DELAY_SECONDS)


def _json_array(text: str) -> list[Any]:
    """Терпимый разбор JSON-массива: модель может обернуть его в текст или ```-блок."""
    start = text.find("[")
    end = text.rfind("]")
    if start == -1 or end <= start:
        return []
    try:
        raw = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        logger.warning("GigaChat answer is not valid JSON")
        return []
    return raw if isinstance(raw, list) else []


def _parse_technologies(text: str) -> list[TechnologySuggestion]:
    suggestions: list[TechnologySuggestion] = []
    for item in _json_array(text)[:_MAX_TECHNOLOGIES]:
        suggestion = _technology(item)
        if suggestion is not None:
            suggestions.append(suggestion)
    return suggestions


def _parse_kpis(text: str) -> list[KpiSuggestion]:
    kpis = [
        kpi
        for kpi in (_kpi(item) for item in _json_array(text)[:_MAX_KPIS])
        if kpi is not None
    ]
    return _normalize_weights(kpis)


def _kpi(item: Any) -> KpiSuggestion | None:
    if not isinstance(item, dict):
        return None
    name = item.get("name")
    target = item.get("target")
    unit = item.get("unit")
    weight = item.get("weight")
    if not isinstance(name, str) or not name.strip():
        return None
    # Модель может вернуть target строкой («40»), поэтому принимаем и числа, и цифры в строке.
    target_value = _number(target)
    if target_value is None:
        return None
    return KpiSuggestion(
        name=name.strip()[:_MAX_KPI_NAME_CHARS],
        target=target_value,
        unit=unit.strip() if isinstance(unit, str) and unit.strip() else "%",
        weight=min(max(_number(weight) or 0.0, 0.0), 1.0),
    )


def _number(value: Any) -> float | None:
    """Число из числа или строки с цифрами; `bool` числом не считается."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(",", ".").strip())
        except ValueError:
            return None
    return None


def _normalize_weights(kpis: list[KpiSuggestion]) -> list[KpiSuggestion]:
    """Веса KPI — доли приёмки: приводим их к сумме 1, иначе распределяем поровну."""
    if not kpis:
        return kpis
    total = sum(kpi.weight for kpi in kpis)
    weights = (
        [kpi.weight / total for kpi in kpis]
        if total > 0
        else [1 / len(kpis)] * len(kpis)
    )
    for kpi, weight in zip(kpis, weights, strict=True):
        kpi.weight = round(weight, 2)
    return kpis


def _technology(item: Any) -> TechnologySuggestion | None:
    if not isinstance(item, dict):
        return None
    name = item.get("name")
    why = item.get("why")
    if not isinstance(name, str) or not name.strip():
        return None
    return TechnologySuggestion(
        name=name.strip()[:_MAX_NAME_CHARS],
        why=why.strip()[:_MAX_WHY_CHARS] if isinstance(why, str) else "",
    )
