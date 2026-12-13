"""Сценарий «суммаризация ТЗ через LLM»: четыре запроса к Polza.ai и фолбэк без ключа."""

from __future__ import annotations

import httpx
import pytest
from httpx import AsyncClient

from app.main import app as fastapi_app
from app.modules.diagnostic.infra.giga import GigaChatClient, GigaChatDiagnosticSummarizer
from app.modules.diagnostic.service import (
    DiagnosticSummaryService,
    get_diagnostic_summary_service,
)

SUMMARY_URL = "/api/v1/customer/diagnostics/summary"
LLM_URL = "https://polza.ai/api/v1/chat/completions"

ANSWERS = {
    "role": "финансовый директор",
    "industry": "оптовая торговля стройматериалами, 85 сотрудников",
    "goal": "снизить себестоимость обработки заказа",
    "pain": "4 менеджера по 3 часа в день сводят прайсы поставщиков в Excel",
    "baseline": "3 человека, 60 часов в неделю, 8% ошибок в ценах",
    "data": "1С:УТ, Excel с прайсами, история заказов за 3 года",
    "constraints": "152-ФЗ, только свой контур",
    "kpis": "время подготовки КП с 3 дней до 4 часов",
    "extra": "с марта переходим на новую ERP",
}


def _completion(content: str) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"role": "assistant", "content": content}}],
            "usage": {"total_tokens": 42},
        },
    )


def _override_summarizer(handler) -> None:
    summarizer = GigaChatDiagnosticSummarizer(
        GigaChatClient(
            api_key="test-key",
            api_url="https://polza.ai/api/v1",
            model="sber/gigachat-4-37b-a3",
            transport=httpx.MockTransport(handler),
        )
    )
    fastapi_app.dependency_overrides[get_diagnostic_summary_service] = (
        lambda: DiagnosticSummaryService(summarizer)
    )


@pytest.mark.asyncio
async def test_llm_summary_replaces_tz_and_technologies(api_client: AsyncClient, api_data: dict):
    """Модель ответила 2xx: ТЗ, технологии, KPI и эффект берутся из её ответа, не из шаблона."""
    prompts: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = request.read().decode()
        prompts.append(body)
        if "описать ожидаемый эффект" in body:
            return _completion(
                "Менеджеры перестанут сводить прайсы вручную: КП будет собираться "
                "за часы, а ошибки в ценах снизятся до целевых 2%."
            )
        if "доля KPI в приёмке" in body:
            return _completion(
                '[{"name": "Время подготовки КП", "target": 4, "unit": "час", "weight": 0.6}, '
                '{"name": "Ошибки в ценах", "target": 2, "unit": "%", "weight": 0.4}]'
            )
        if "1–3 ИИ-технологии" in body:
            return _completion(
                '```json\n[{"name": "LLM-ассистент с RAG по прайсу", '
                '"why": "Собирает КП по каталогу и прайсу без ручного сведения цен."}]\n```'
            )
        return _completion(
            "Пилот для финансового директора: снизить себестоимость обработки заказа."
        )

    _override_summarizer(handler)

    response = await api_client.post(
        SUMMARY_URL, json=ANSWERS, headers={"X-User-Id": str(api_data["owner_id"])}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "llm"
    assert body["draft_tz"] == (
        "Пилот для финансового директора: снизить себестоимость обработки заказа."
    )
    assert [tech["name"] for tech in body["technologies"]] == [
        "LLM-ассистент с RAG по прайсу"
    ]
    assert [kpi["name"] for kpi in body["target_kpis"]] == [
        "Время подготовки КП",
        "Ошибки в ценах",
    ]
    assert [kpi["target"] for kpi in body["target_kpis"]] == [4, 2]
    assert [kpi["weight"] for kpi in body["target_kpis"]] == [0.6, 0.4]
    assert body["expected_effect"] == (
        "Менеджеры перестанут сводить прайсы вручную: КП будет собираться "
        "за часы, а ошибки в ценах снизятся до целевых 2%."
    )
    # Четыре отдельных запроса: ТЗ, технологии, KPI и эффект — все ушли на Polza.ai.
    assert len(prompts) == 4


@pytest.mark.asyncio
async def test_long_free_form_answer_still_goes_to_llm(api_client: AsyncClient, api_data: dict):
    """Свободный ответ на 3000+ символов — валидный ввод, а не повод уйти в фолбэк."""
    long_answer = "Мир сложнее, чем кажется. " * 120

    def handler(request: httpx.Request) -> httpx.Response:
        body = request.read().decode()
        assert long_answer.strip()[:50] in body
        if "описать ожидаемый эффект" in body:
            return _completion("Эффект: меньше рутины.")
        if "доля KPI в приёмке" in body:
            return _completion('[{"name": "Время на операцию", "target": 20, "unit": "мин"}]')
        if "1–3 ИИ-технологии" in body:
            return _completion('[{"name": "LLM-ассистент", "why": "Снимает рутину."}]')
        return _completion("Черновик ТЗ для пилота.")

    _override_summarizer(handler)

    response = await api_client.post(
        SUMMARY_URL,
        json={**ANSWERS, "extra": long_answer},
        headers={"X-User-Id": str(api_data["owner_id"])},
    )

    assert response.status_code == 200
    assert response.json()["source"] == "llm"


@pytest.mark.asyncio
async def test_llm_failure_falls_back_to_stub_scheme(api_client: AsyncClient, api_data: dict):
    """Ответ не 2xx или нет ключа: шлюз отдаёт пустые поля, фронт идёт по старой схеме."""
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        return httpx.Response(401, json={"error": {"code": "UNAUTHORIZED"}})

    _override_summarizer(handler)

    response = await api_client.post(
        SUMMARY_URL, json=ANSWERS, headers={"X-User-Id": str(api_data["owner_id"])}
    )

    assert response.status_code == 200
    assert response.json() == {
        "source": "fallback",
        "draft_tz": None,
        "technologies": None,
        "target_kpis": None,
        "expected_effect": None,
    }

    # Без ключа запросы к LLM не уходят вовсе — тоже фолбэк.
    fastapi_app.dependency_overrides[get_diagnostic_summary_service] = (
        lambda: DiagnosticSummaryService(
            GigaChatDiagnosticSummarizer(
                GigaChatClient(api_key=None, api_url=LLM_URL, model="sber/gigachat-4-37b-a3")
            )
        )
    )
    calls.clear()
    response = await api_client.post(
        SUMMARY_URL, json=ANSWERS, headers={"X-User-Id": str(api_data["owner_id"])}
    )
    assert response.json()["source"] == "fallback"
    assert calls == []
