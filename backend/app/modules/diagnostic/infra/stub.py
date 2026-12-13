import re

from app.modules.diagnostic.domain.ports import DiagnosticProfile, Message

# «иб» как аббревиатура: без границ слова матчится внутри «ошибки», «гибкий».
_IB_PATTERN = re.compile(r"(?<![а-яё])иб(?![а-яё])")

QUESTIONS = [
    "Кто вы в компании и за что отвечаете? (финансовый, операционный или коммерческий директор)",
    "Чем занимается компания и сколько в ней людей?",
    "Какая цель стоит на ближайшие 6–12 месяцев?",
    "Где сейчас теряете деньги и время: какой процесс болит сильнее всего?",
    "Как процесс устроен сейчас и сколько он стоит: люди, часы, доля ошибок?",
    "Какие данные и системы уже есть в компании (1С, CRM, Excel, сканы)?",
    "Какие ограничения и требования нужно учесть (152-ФЗ, ИБ, on-premise)?",
    "Какой измеримый KPI должен улучшиться и какой эффект ждёте?",
    "Какой бюджет готовы выделить на внедрение решения?",
]

_INDUSTRY_KEYWORDS = [
    ("ритейл", "retail"),
    ("retail", "retail"),
    ("опт", "wholesale"),
    ("финтех", "fintech"),
    ("fintech", "fintech"),
    ("медиц", "healthcare"),
    ("healthcare", "healthcare"),
    ("логист", "logistics"),
    ("доставк", "logistics"),
    ("строит", "construction"),
    ("производ", "manufacturing"),
    ("услуг", "b2b_services"),
]

_FORMAT_KEYWORDS = [
    ("csv", "csv"),
    ("jsonl", "jsonl"),
    ("json", "json"),
    ("api", "api"),
    ("excel", "xlsx"),
    ("1с", "1c"),
    ("pdf", "pdf"),
    ("скан", "scan"),
]

# Боль → рекомендуемые ИИ-технологии (тот же маппинг, что и на фронтенде).
_TECHNOLOGY_RULES = [
    (
        ("кп", "смет", "прайс", "коммерческ", "предложени"),
        ("rag_llm", "LLM-ассистент с RAG по прайсу и каталогу"),
    ),
    (
        ("накладн", "счет", "счёт", "pdf", "скан", "документ"),
        ("ocr", "OCR и извлечение реквизитов"),
    ),
    (
        ("обращени", "поддержк", "тикет", "типов"),
        ("classification", "Классификация обращений"),
    ),
    (
        ("закуп", "поставщик", "сравн"),
        ("document_compare", "Сверка коммерческих предложений"),
    ),
    (
        ("дефицит", "неликвид", "склад", "спрос", "запас"),
        ("demand_forecast", "Прогноз спроса"),
    ),
    (
        ("дебитор", "отсрочк", "платеж", "платёж"),
        ("payment_scoring", "Скоринг платёжной дисциплины"),
    ),
    (
        ("отток", "удержан", "лояльн"),
        ("churn_scoring", "Скоринг оттока клиентов"),
    ),
    (
        ("марж", "себесто", "издержк", "стоимост"),
        ("unit_economics", "Аналитика юнит-экономики"),
    ),
    (
        ("тендер", "44-фз", "223-фз", "опросн"),
        ("tender_assistant", "Ассистент по тендерной документации"),
    ),
]

_DEFAULT_TECHNOLOGY = ("llm_assistant", "LLM-ассистент по внутренним процессам")


def _detect_industry(text: str) -> str:
    t = text.lower()
    for keyword, name in _INDUSTRY_KEYWORDS:
        if keyword in t:
            return name
    return text.strip()[:80] or "unknown"


def _parse_constraints(text: str) -> dict:
    t = text.lower()
    formats = [fmt for keyword, fmt in _FORMAT_KEYWORDS if keyword in t]
    if not formats:
        formats = ["csv"]
    compliance = []
    if "152" in t or "персональн" in t or "пдн" in t:
        compliance.append("152-ФЗ")
    if _IB_PATTERN.search(t) or "безопасн" in t:
        compliance.append("ИБ")
    if "on-prem" in t or "контур" in t or "сервер" in t:
        compliance.append("on-premise")
    # Обезличивание запрашивают отдельно: 152-ФЗ и ПДн сами по себе его не требуют.
    anonymization = "required" if ("обезлич" in t or "аноним" in t) else "optional"
    return {"data_formats": formats, "compliance": compliance, "anonymization": anonymization}


def _parse_budget(text: str) -> float:
    digits = "".join(ch for ch in text if ch.isdigit())
    return float(digits) if digits else 600_000.0


def pick_technologies(*texts: str) -> list[dict]:
    """Бизнес знает цель и KPI, но не знает технологию — подбираем её по описанной боли."""
    haystack = " ".join(t for t in texts if t).lower()
    picked: list[dict] = []
    seen: set[str] = set()
    for keywords, (code, name) in _TECHNOLOGY_RULES:
        if code in seen or not any(keyword in haystack for keyword in keywords):
            continue
        seen.add(code)
        picked.append({"code": code, "name": name})
        if len(picked) == 3:
            break
    if not picked:
        code, name = _DEFAULT_TECHNOLOGY
        picked.append({"code": code, "name": name})
    return picked


def _kpi(code: str, name: str, target: float, unit: str, weight: float) -> dict:
    return {"code": code, "name": name, "target": target, "unit": unit, "weight": weight}


def pick_kpis(text: str) -> list[dict]:
    t = text.lower()
    if any(word in t for word in ("врем", "минут", "час", "дн")):
        return [
            _kpi("time", "Время на операцию", 20, "мин", 0.6),
            _kpi("latency", "Задержка агента", 900, "мс", 0.4),
        ]
    if any(word in t for word in ("стоимост", "себесто", "издержк", "деньг")):
        return [
            _kpi("cost", "Стоимость обработки", 40, "%", 0.6),
            _kpi("manual", "Ручные часы", 30, "%", 0.4),
        ]
    if any(word in t for word in ("ошибк", "брак")):
        return [
            _kpi("errors", "Доля ошибок", 2, "%", 0.7),
            _kpi("manual", "Ручные часы", 30, "%", 0.3),
        ]
    if any(word in t for word in ("конверс", "выручк", "марж")):
        return [
            _kpi("conversion", "Конверсия", 15, "%", 0.6),
            _kpi("errors", "Доля ошибок", 2, "%", 0.4),
        ]
    if any(word in t for word in ("f1", "точност")):
        return [
            _kpi("f1", "Точность F1", 0.9, "f1", 0.6),
            _kpi("latency", "Задержка", 500, "мс", 0.4),
        ]
    return [_kpi("manual", "Снижение ручного труда", 30, "%", 1)]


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

        def answer(index: int) -> str:
            return answers[index].strip() if len(answers) > index else ""

        role = answer(0) or "ЛПР"
        industry = _detect_industry(answer(1))
        goal = answer(2) or "Повысить эффективность процессов"
        pain = answer(3) or "Процессы выполняются вручную"
        baseline = answer(4) or "Не указано"
        data = answer(5) or "Не указано"
        constraints_raw = answer(6)
        constraints = _parse_constraints(f"{data} {constraints_raw}")
        effect = answer(7) or "Снизить ручной труд на 30%"
        budget = _parse_budget(answer(8))
        technologies = pick_technologies(pain, goal, data)
        technologies_text = "; ".join(tech["name"] for tech in technologies)
        target_kpis = pick_kpis(effect)
        constraints_note = constraints_raw or "без жёстких ограничений"

        draft_tz = (
            f"Внедрение искуственного интеллекта (ИИ) для роли «{role}»: {goal}. "
            f"Процесс: {pain} Сейчас: {baseline}. "
            f"Данные и системы: {data}. Ограничения: {constraints_note}. "
            f"Рекомендуемые ИИ-технологии: {technologies_text}. "
            f"Критерий приёмки: {effect}. "
            f"Формат: внедрение 6–8 недель, приёмка KPI по плану/факту, оплата траншами из эскроу."
        )
        return DiagnosticProfile(
            industry=industry,
            pain=pain,
            constraints=constraints,
            draft_tz=draft_tz,
            expected_effect=effect,
            agent_steps=[
                "Зафиксировали роль ЛПР, цель и KPI",
                "Описали baseline процесса и данные",
                f"Подобрали технологии: {technologies_text}",
                "Тестовый ИИ 6–8 недель на ограниченном контуре",
                "Приёмка KPI и выпуск транша из эскроу",
            ],
            budget=budget,
            target_kpis=target_kpis,
            role=role,
            goal=goal,
            technologies=technologies,
            baseline=baseline,
            data=data,
        )
