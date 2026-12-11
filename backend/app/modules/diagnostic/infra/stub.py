from app.modules.diagnostic.domain.ports import DiagnosticProfile, Message

QUESTIONS = [
    "В какой отрасли работает ваш бизнес?",
    "Какой процесс или боль вы хотите улучшить с помощью ИИ?",
    "Какие ограничения по данным есть (форматы, регуляторика, обезличивание)?",
    "Какой целевой KPI и ожидаемый эффект хотите получить?",
    "Какой бюджет пилота вы готовы выделить (в рублях)?",
]

_INDUSTRY_KEYWORDS = [
    ("ритейл", "retail"),
    ("retail", "retail"),
    ("финтех", "fintech"),
    ("fintech", "fintech"),
    ("медиц", "healthcare"),
    ("healthcare", "healthcare"),
    ("логист", "logistics"),
    ("производ", "manufacturing"),
]

_FORMAT_KEYWORDS = [
    ("csv", "csv"),
    ("jsonl", "jsonl"),
    ("json", "json"),
    ("api", "api"),
    ("excel", "xlsx"),
]


def _detect_industry(text: str) -> str:
    t = text.lower()
    for keyword, name in _INDUSTRY_KEYWORDS:
        if keyword in t:
            return name
    return text.strip() or "unknown"


def _parse_constraints(text: str) -> dict:
    t = text.lower()
    formats = [fmt for keyword, fmt in _FORMAT_KEYWORDS if keyword in t]
    if not formats:
        formats = ["csv"]
    compliance = []
    if "152" in t or "персональн" in t or "пдн" in t:
        compliance.append("152-ФЗ")
    anonymization = "required" if ("обезлич" in t or "аноним" in t) else "optional"
    return {"data_formats": formats, "compliance": compliance, "anonymization": anonymization}


def _parse_budget(text: str) -> float:
    digits = "".join(ch for ch in text if ch.isdigit())
    return float(digits) if digits else 500_000.0


class StubDiagnosticAgent:
    """Deterministic questionnaire + draft-TZ generator (no real LLM calls)."""

    def opening_question(self) -> str:
        return QUESTIONS[0]

    def next_question(self, history: list[Message]) -> str | None:
        answered = sum(1 for m in history if m.sender == "customer")
        if answered >= len(QUESTIONS):
            return None
        return QUESTIONS[answered]

    async def generate_profile(self, history: list[Message]) -> DiagnosticProfile:
        answers = [m.content for m in history if m.sender == "customer"]
        industry = _detect_industry(answers[0] if len(answers) > 0 else "")
        pain = answers[1] if len(answers) > 1 else ""
        constraints = _parse_constraints(answers[2] if len(answers) > 2 else "")
        effect = answers[3] if len(answers) > 3 else ""
        budget = _parse_budget(answers[4] if len(answers) > 4 else "")
        target_kpis = [
            {"code": "f1", "name": "Точность", "target": 0.9, "unit": "f1", "weight": 0.6},
            {"code": "latency", "name": "Задержка", "target": 500, "unit": "ms", "weight": 0.4},
        ]
        draft_tz = (
            f"Пилот по улучшению процесса «{pain}» в отрасли {industry}. "
            f"Ограничения: {constraints}. Ожидаемый эффект: {effect}."
        )
        return DiagnosticProfile(
            industry=industry,
            pain=pain,
            constraints=constraints,
            draft_tz=draft_tz,
            expected_effect=effect,
            agent_steps=[
                "Собран контекст диалога",
                "Определена отрасль",
                "Зафиксированы ограничения по данным",
                "Выделены целевые KPI",
                "Сформирован черновик ТЗ",
            ],
            budget=budget,
            target_kpis=target_kpis,
        )
