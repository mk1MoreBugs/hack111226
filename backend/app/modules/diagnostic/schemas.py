import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MessageRead(BaseModel):
    sender: str
    content: str
    created_at: datetime


class LeadRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    title: str
    industry: str
    pain: str
    budget: float
    constraints: dict
    baseline: dict
    target_kpis: list
    diagnostic_profile: dict
    generated_by: str
    created_at: datetime


class DiagnosticSessionRead(BaseModel):
    id: uuid.UUID
    status: str
    messages: list[MessageRead] = []
    next_question: str | None = None
    lead: LeadRead | None = None
    created_at: datetime


class DiagnosticSessionListItem(BaseModel):
    id: uuid.UUID
    status: str
    lead: LeadRead | None = None
    created_at: datetime


class AnswerMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=8000)


class DialogueMessage(BaseModel):
    """Одна реплика AI-диагностики: бот спрашивает, ЛПР отвечает."""

    model_config = ConfigDict(extra="forbid")

    author: Literal["bot", "user"]
    text: str = Field(min_length=1, max_length=8000)


class LeadCreate(BaseModel):
    """Заявка целиком, одним запросом: сессия диагностики + диалог + сама заявка.

    Фронтенд не создаёт сессию и сообщения по отдельности — шлюз делает это
    транзакционно, чтобы черновик/опубликованная заявка не оставались без истории.
    """

    model_config = ConfigDict(extra="forbid")

    status: Literal["draft", "published"] = "draft"
    title: str = Field(min_length=1, max_length=255)
    industry: str = Field(default="", max_length=128)
    pain: str = Field(default="", max_length=8000)
    budget: float = Field(default=0, ge=0)
    constraints: dict = Field(default_factory=dict)
    baseline: dict = Field(default_factory=dict)
    target_kpis: list = Field(default_factory=list)
    diagnostic_profile: dict = Field(default_factory=dict)
    dialogue: list[DialogueMessage] = Field(default_factory=list)


class LeadUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    industry: str | None = None
    pain: str | None = None
    budget: float | None = None
    constraints: dict | None = None
    baseline: dict | None = None
    target_kpis: list | None = None
    # Правится в черновике: сервис вмерживает текст в `diagnostic_profile`, не затирая остальное.
    draft_tz: str | None = Field(default=None, max_length=20000)


class DiagnosticSummaryRequest(BaseModel):
    """Ответы опросника, из которых LLM собирает ТЗ и рекомендованные технологии."""

    model_config = ConfigDict(extra="forbid")

    role: str = Field(default="", max_length=500)
    industry: str = Field(default="", max_length=500)
    goal: str = Field(default="", max_length=4000)
    pain: str = Field(default="", max_length=8000)
    baseline: str = Field(default="", max_length=4000)
    data: str = Field(default="", max_length=4000)
    constraints: str = Field(default="", max_length=4000)
    kpis: str = Field(default="", max_length=4000)
    # Свободный ответ ЛПР: люди вставляют целые письма и ТЗ, 2000 символов мало.
    extra: str = Field(default="", max_length=8000)


class TechnologyRead(BaseModel):
    code: str
    name: str
    why: str


class KpiRead(BaseModel):
    code: str
    name: str
    target: float
    unit: str
    weight: float = 1.0


class DiagnosticSummaryRead(BaseModel):
    """`source = llm` — все поля пришли из LLM; иначе фронт работает по старой схеме."""

    source: Literal["llm", "fallback"]
    draft_tz: str | None = None
    technologies: list[TechnologyRead] | None = None
    target_kpis: list[KpiRead] | None = None
    expected_effect: str | None = None
