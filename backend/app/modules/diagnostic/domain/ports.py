from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol, TypeVar

T = TypeVar("T")


@dataclass
class Message:
    sender: str  # "customer" | "agent"
    content: str
    # Время сообщения нужно только для отдачи истории клиенту (MessageRead).
    created_at: datetime | None = None


@dataclass
class DiagnosticProfile:
    industry: str
    pain: str
    constraints: dict
    draft_tz: str
    expected_effect: str
    agent_steps: list[str] = field(default_factory=list)
    budget: float = 0.0
    target_kpis: list[dict] = field(default_factory=list)
    # Decision-maker context: who answers, the goal pursued and the suggested AI technologies.
    role: str = ""
    goal: str = ""
    technologies: list[dict] = field(default_factory=list)
    baseline: str = ""
    data: str = ""


@dataclass
class DiagnosticBrief:
    """Ответы ЛПР в том виде, в котором они уходят в LLM на суммаризацию."""

    role: str = ""
    industry: str = ""
    goal: str = ""
    pain: str = ""
    baseline: str = ""
    data: str = ""
    constraints: str = ""
    kpis: str = ""
    extra: str = ""


@dataclass
class TechnologySuggestion:
    """Одна рекомендованная ИИ-технология из ответа LLM."""

    name: str
    why: str


@dataclass
class KpiSuggestion:
    """Один целевой KPI из ответа LLM: что меряем, целевое значение и вес приёмки."""

    name: str
    target: float
    unit: str
    weight: float


class DiagnosticSummaryPort(Protocol):
    """Четыре отдельных запроса к LLM: ТЗ, технологии, KPI и ожидаемый эффект.

    Каждый метод возвращает `None`, если LLM недоступна, ключа нет или ответ
    не 2xx: вызывающая сторона остаётся на детерминированной схеме.
    """

    async def draft_tz(self, brief: DiagnosticBrief) -> str | None: ...

    async def recommend_technologies(
        self, brief: DiagnosticBrief
    ) -> list[TechnologySuggestion] | None: ...

    async def recommend_kpis(self, brief: DiagnosticBrief) -> list[KpiSuggestion] | None: ...

    async def expected_effect(self, brief: DiagnosticBrief) -> str | None: ...


class DiagnosticAgentPort(Protocol):
    """Converts a diagnostic dialog into a structured task profile."""

    def opening_question(self) -> str: ...

    def next_question(self, history: list[Message]) -> str | None: ...

    async def generate_profile(self, history: list[Message]) -> DiagnosticProfile: ...


class LLMProviderPort(Protocol):
    """Single contract for LLM calls with strict schema validation."""

    async def complete(self, prompt: str, schema: type[T]) -> T: ...
