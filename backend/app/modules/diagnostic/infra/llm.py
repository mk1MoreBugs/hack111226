import json
from typing import TypeVar

import httpx
from pydantic import ValidationError

from app.core.errors import DomainError
from app.modules.diagnostic.domain.ports import DiagnosticProfile, LLMProviderPort, Message

T = TypeVar("T")


def _extract_json(text: str) -> dict:
    """Tolerant JSON extraction from an LLM text response."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1:
            return json.loads(text[start : end + 1])
        raise


class GigaChatProvider(LLMProviderPort):
    def __init__(self, api_url: str | None, api_key: str | None, model: str = "GigaChat") -> None:
        self.api_url = api_url
        self.api_key = api_key
        self.model = model

    async def complete(self, prompt: str, schema: type[T]) -> T:
        if not self.api_url or not self.api_key:
            raise DomainError("GigaChat provider is not configured", code="llm_not_configured")
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{self.api_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"model": self.model, "messages": [{"role": "user", "content": prompt}]},
            )
            resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        return _validate(schema, content)


class YandexGPTProvider(LLMProviderPort):
    def __init__(
        self, api_url: str | None, api_key: str | None, model_uri: str = "gpt://default/yandexgpt"
    ) -> None:
        self.api_url = api_url
        self.api_key = api_key
        self.model_uri = model_uri

    async def complete(self, prompt: str, schema: type[T]) -> T:
        if not self.api_url or not self.api_key:
            raise DomainError("YandexGPT provider is not configured", code="llm_not_configured")
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                self.api_url.rstrip("/"),
                headers={"Authorization": f"Api-Key {self.api_key}"},
                json={
                    "modelUri": self.model_uri,
                    "completionOptions": {"temperature": 0.2, "maxTokens": "2000"},
                    "messages": [{"role": "user", "text": prompt}],
                },
            )
            resp.raise_for_status()
        data = resp.json()
        content = data["result"]["alternatives"][0]["message"]["text"]
        return _validate(schema, content)


def _validate[T](schema: type[T], content: str) -> T:
    parsed = _extract_json(content)
    try:
        return schema.model_validate(parsed)
    except ValidationError as exc:
        raise DomainError(
            f"LLM response failed schema validation: {exc}", code="llm_schema_error"
        ) from exc


class LlmDiagnosticAgent:
    """Real adapter: builds a prompt and calls the LLM with strict schema validation."""

    def __init__(self, provider: LLMProviderPort) -> None:
        self.provider = provider

    def opening_question(self) -> str:
        return "Опишите, пожалуйста, бизнес-задачу, которую хотите решить с помощью ИИ."

    def next_question(self, history: list[Message]) -> str | None:
        return None  # free-form dialog, user completes whenever ready

    async def generate_profile(self, history: list[Message]) -> DiagnosticProfile:
        dialog = "\n".join(f"{m.sender}: {m.content}" for m in history)
        prompt = (
            "Ты — ИИ-диагност B2B-платформы. На основе диалога сформулируй структурированный "
            "профиль задачи. Верни только JSON с полями industry, pain, constraints, draft_tz, "
            f"expected_effect, agent_steps, budget, target_kpis.\n\nДиалог:\n{dialog}"
        )
        return await self.provider.complete(prompt, DiagnosticProfile)
