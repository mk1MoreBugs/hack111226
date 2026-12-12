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


class DiagnosticAgentPort(Protocol):
    """Converts a diagnostic dialog into a structured task profile."""

    def opening_question(self) -> str: ...

    def next_question(self, history: list[Message]) -> str | None: ...

    async def generate_profile(self, history: list[Message]) -> DiagnosticProfile: ...


class LLMProviderPort(Protocol):
    """Single contract for LLM calls with strict schema validation."""

    async def complete(self, prompt: str, schema: type[T]) -> T: ...
