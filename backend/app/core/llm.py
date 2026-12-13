"""Single OpenAI-compatible gateway transport shared by diagnostic and matching.

One method — one HTTP request. Any non-2xx response, a missing key or an
unexpected body shape yields ``None``: the domain layer decides the fallback
itself. An empty string is a distinct outcome (the reasoning budget ate the
tokens) and lets the caller retry.
"""

import logging

import httpx

logger = logging.getLogger(__name__)

_REQUEST_TIMEOUT_SECONDS = 30.0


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
