"""Static rule data for the matching engine.

This is the only allowed hardcoding in the engine, and it comes in exactly two
flavours required by the honesty rules: synonym/industry dictionaries and the
per-profile component weights. Nothing here depends on a particular lead or
performer id.
"""

from __future__ import annotations

from app.modules.matching.domain.ports import COMPONENT_KEYS

# ---------------------------------------------------------------------------
# Text normalization
# ---------------------------------------------------------------------------

STOP_WORDS: frozenset[str] = frozenset(
    {
        "для",
        "что",
        "как",
        "это",
        "этот",
        "эта",
        "эти",
        "этом",
        "этой",
        "этих",
        "того",
        "такой",
        "такие",
        "таких",
        "при",
        "про",
        "без",
        "вот",
        "так",
        "еще",
        "ещё",
        "все",
        "всё",
        "кто",
        "кому",
        "его",
        "нее",
        "неё",
        "надо",
        "можно",
        "нужно",
        "будет",
        "есть",
        "быть",
        "они",
        "оно",
        "она",
        "или",
        "уже",
        "даже",
        "бы",
        "ли",
        "же",
        "из",
        "за",
        "от",
        "до",
        "по",
        "во",
        "со",
        "об",
        "обо",
        "ко",
        "не",
        "ни",
        "на",
        "в",
        "с",
        "и",
        "а",
        "то",
        "чем",
        "где",
        "когда",
        "почему",
        "зачем",
        "который",
        "которые",
        "которых",
        "только",
        "также",
        "очень",
        "более",
        "менее",
        "самый",
        "самая",
        "свое",
        "свой",
        "свои",
        "свою",
        "своей",
        "любой",
        "любых",
        "всех",
        "всем",
        "всему",
        "мы",
        "вы",
        "он",
        "под",
        "над",
        "после",
        "между",
        "через",
    }
)

# ---------------------------------------------------------------------------
# Industry canonicalization
# ---------------------------------------------------------------------------

# canon -> tuple of synonyms (lower-case, ё already replaced by е by the caller).
INDUSTRY_SYNONYMS: dict[str, tuple[str, ...]] = {
    "оптовая торговля": ("оптовая торговля", "опт", "wholesale", "b2b-торговля"),
    "финтех": ("финтех", "финансовые услуги", "финансы", "банк", "банки", "fintech"),
    "ритейл": ("ритейл", "розница", "розничная торговля", "retail"),
    "логистика": ("логистика", "доставка", "транспортная компания"),
    "закупки": ("закупки", "закупка", "procurement", "снабжение"),
    "hr": ("hr", "персонал", "кадры", "кадровый"),
    "поддержка": ("поддержка", "поддержка клиентов", "колл-центр"),
    "образование": ("образование", "обучение"),
    "услуги": ("услуги", "сервис", "b2b-услуги", "b2b-сервис", "сети услуг"),
    "продажи": ("продажи", "b2b-продажи"),
    "производство": ("производство", "производственный"),
    "строительство": ("строительство", "стройка"),
    "дистрибуция": ("дистрибуция", "дистрибьютор"),
    "электронная коммерция": ("электронная коммерция", "e-commerce", "ecommerce"),
    "оборудование": ("оборудование", "техника"),
    "торговля": ("торговля", "торговый"),
}

_SYNONYM_TO_CANON: dict[str, str] = {
    synonym: canon for canon, synonyms in INDUSTRY_SYNONYMS.items() for synonym in synonyms
}

# Neighbouring industries. Used for the softer 0.4 industry match.
INDUSTRY_ADJACENCY: dict[str, tuple[str, ...]] = {
    "оптовая торговля": ("ритейл", "торговля", "дистрибуция", "закупки"),
    "ритейл": ("оптовая торговля", "торговля", "электронная коммерция"),
    "торговля": ("оптовая торговля", "ритейл", "дистрибуция"),
    "дистрибуция": ("оптовая торговля", "логистика", "торговля"),
    "логистика": ("дистрибуция", "электронная коммерция", "оптовая торговля"),
    "электронная коммерция": ("ритейл", "логистика", "услуги"),
    "закупки": ("оптовая торговля", "производство", "строительство"),
    "производство": ("закупки", "строительство", "оптовая торговля"),
    "строительство": ("производство", "закупки"),
    "услуги": ("поддержка", "образование", "продажи"),
    "поддержка": ("услуги", "hr"),
    "продажи": ("услуги", "оптовая торговля"),
    "hr": ("поддержка", "образование"),
    "образование": ("услуги", "hr"),
    "финтех": ("поддержка", "услуги"),
}


def canonicalize_industry(name: str) -> str:
    key = (name or "").strip().lower().replace("ё", "е")
    return _SYNONYM_TO_CANON.get(key, key)


def adjacent_industries(canon: str) -> tuple[str, ...]:
    return INDUSTRY_ADJACENCY.get(canon, ())


# ---------------------------------------------------------------------------
# Task type detection
# ---------------------------------------------------------------------------

TASK_TYPE_ORDER: tuple[str, ...] = (
    "classification",
    "extraction",
    "assistant",
    "routing",
    "analytics",
    "document_drafting",
    "planning",
    "onboarding",
)

# Engine task-type key -> human-readable label shown to the decision maker.
TASK_TYPE_LABELS: dict[str, str] = {
    "classification": "классификация",
    "extraction": "извлечение данных",
    "assistant": "ассистент",
    "routing": "маршрутизация",
    "analytics": "аналитика",
    "document_drafting": "подготовка документов",
    "planning": "планирование",
    "onboarding": "адаптация сотрудников",
}


def task_type_label(key: str) -> str:
    return TASK_TYPE_LABELS.get(key, key)


# task_type -> keyword patterns (applied on lower-cased, ё->е text).
TASK_TYPE_PATTERNS: dict[str, tuple[str, ...]] = {
    "classification": (
        r"классифиц",
        r"размет",
        r"сортировк",
        r"температур",
        r"тональност",
        r"категориз",
        r"квалификац",
        r"холодн|тёпл|тепл|горяч",
    ),
    "extraction": (
        r"извлеч",
        r"распознав",
        r"реквизит",
        r"парсинг|\bпарс\b",
        r"выделен",
        r"\bocr\b",
        r"\bсчёт|\bсчет",
    ),
    "assistant": (
        r"ассистент",
        r"помощник",
        r"чат.?бот",
        r"консульт",
        r"ответы по",
        r"ответы на",
        r"типовых ответ",
        r"\bрезюме\b",
        r"следующ",
        r"протокол",
        r"напомина",
    ),
    "routing": (
        r"маршрутизац",
        r"распределен",
        r"назначен",
        r"направлять",
        r"эскалац",
        r"очеред",
    ),
    "analytics": (
        r"сводк",
        r"отчёт|отчет",
        r"\bkpi\b",
        r"метрик",
        r"дашборд",
        r"отклонен",
        r"прогноз",
        r"аналитик",
        r"причин",
    ),
    "document_drafting": (
        r"коммерческ",
        r"\bкп\b",
        r"черновик",
        r"договор",
        r"предложен",
        r"заявк",
        r"документ",
    ),
    "planning": (
        r"\bплан\b",
        r"планирован",
        r"расписан",
        r"маршрут",
        r"график",
        r"диспетчер",
        r"окн",
    ),
    "onboarding": (
        r"адаптац",
        r"онбординг",
        r"новичок",
        r"новых сотрудник",
        r"регламент",
        r"обучени",
    ),
}

# task_type -> neighbouring task types, used for the 0.5 "related" match.
TASK_TYPE_ADJACENCY: dict[str, tuple[str, ...]] = {
    "classification": ("routing", "extraction", "analytics"),
    "routing": ("classification", "assistant"),
    "extraction": ("classification", "document_drafting"),
    "assistant": ("routing", "onboarding"),
    "analytics": ("classification", "document_drafting"),
    "document_drafting": ("extraction", "planning"),
    "planning": ("document_drafting", "onboarding", "routing"),
    "onboarding": ("planning", "assistant"),
}


# ---------------------------------------------------------------------------
# Known systems (extracted from the lead text, in addition to constraints.systems)
# ---------------------------------------------------------------------------

# canon -> tuple of spellings matched against the lead text (lower-cased).
KNOWN_SYSTEMS: dict[str, tuple[str, ...]] = {
    "amocrm": ("amocrm", "amo crm", "амоcrm", "амо crm"),
    "битрикс24": ("битрикс24", "bitrix24", "битрикс"),
    "1с": ("1с", "1c"),
    "crm": ("crm", "црм"),
    "erp": ("erp", "ерп"),
    "telegram": ("telegram", "телеграм"),
    "datalens": ("datalens", "даталенс"),
    "мойсклад": ("мойсклад", "moysklad"),
    "dify": ("dify", "дифай"),
}


def canonicalize_system(name: str) -> str:
    key = (name or "").strip().lower().replace("ё", "е")
    if key.startswith("1с") or key.startswith("1c"):
        # 1С:УНФ, 1С:Бухгалтерия, 1C:ERP and friends are all the same 1С family.
        return "1с"
    if "битрикс" in key:
        return "битрикс24"
    if "amocrm" in key or "амо" in key:
        return "amocrm"
    if key in ("crm", "црм"):
        return "crm"
    if key in ("erp", "ерп"):
        return "erp"
    if "telegram" in key or "телеграм" in key:
        return "telegram"
    if "datalens" in key or "даталенс" in key:
        return "datalens"
    if "мойсклад" in key or "moysklad" in key:
        return "мойсклад"
    if "dify" in key:
        return "dify"
    if key in ("почта", "email", "e-mail"):
        return "почта"
    return key


# A class is a family of interchangeable systems. Matching an amoCRM-profile to
# a "CRM" lead is a strong (0.6) match, not a miss.
SYSTEM_CLASSES: dict[str, str] = {
    "amocrm": "crm",
    "битрикс24": "crm",
    "crm": "crm",
    "1с": "erp",
    "erp": "erp",
    "мойсклад": "erp",
    "datalens": "bi",
    "telegram": "messenger",
    "почта": "messenger",
    "dify": "ai",
}

# Neighbouring classes: they share data and workflows but are not interchangeable.
# CRM ↔ ERP is the canonical example (a CRM lead can be served by an ERP integrator).
SYSTEM_ADJACENCY: dict[str, tuple[str, ...]] = {
    "crm": ("erp",),
    "erp": ("crm",),
    "bi": ("erp",),
    "messenger": ("crm",),
    "ai": ("crm", "bi"),
}


def system_class(name: str) -> str | None:
    return SYSTEM_CLASSES.get(canonicalize_system(name))


def is_known_system(name: str) -> bool:
    canon = canonicalize_system(name)
    return canon in KNOWN_SYSTEMS or canon in SYSTEM_CLASSES


def systems_adjacent(left: str, right: str) -> bool:
    left_canon, right_canon = canonicalize_system(left), canonicalize_system(right)
    if right_canon in SYSTEM_ADJACENCY.get(left_canon, ()):
        return True
    if left_canon in SYSTEM_ADJACENCY.get(right_canon, ()):
        return True
    left_class, right_class = system_class(left_canon), system_class(right_canon)
    if not left_class or not right_class:
        return False
    return (
        right_class in SYSTEM_ADJACENCY.get(left_class, ())
        or left_class in SYSTEM_ADJACENCY.get(right_class, ())
    )


def system_match_level(lead_system: str, candidate_system: str) -> float:
    """How well one candidate system covers one lead system: 1.0/0.6/0.3/0."""
    lead_canon, cand_canon = canonicalize_system(lead_system), canonicalize_system(candidate_system)
    if lead_canon == cand_canon:
        return 1.0
    lead_class, cand_class = system_class(lead_canon), system_class(cand_canon)
    if lead_class and lead_class == cand_class:
        return 0.6
    if systems_adjacent(lead_canon, cand_canon):
        return 0.3
    return 0.0


# ---------------------------------------------------------------------------
# Component weights per profile. Each profile sums to 1.0.
# ---------------------------------------------------------------------------

WEIGHTS: dict[str, dict[str, float]] = {
    "balanced": {
        "semantic": 0.30,
        "domain": 0.15,
        "evidence": 0.22,
        "systems": 0.07,
        "commercial": 0.13,
        "operational": 0.08,
        "trust": 0.05,
    },
    "cheap": {
        "semantic": 0.26,
        "domain": 0.12,
        "evidence": 0.16,
        "systems": 0.07,
        "commercial": 0.24,
        "operational": 0.09,
        "trust": 0.06,
    },
    "quality": {
        "semantic": 0.28,
        "domain": 0.14,
        "evidence": 0.28,
        "systems": 0.08,
        "commercial": 0.07,
        "operational": 0.05,
        "trust": 0.10,
    },
    "fast": {
        "semantic": 0.30,
        "domain": 0.13,
        "evidence": 0.15,
        "systems": 0.10,
        "commercial": 0.10,
        "operational": 0.16,
        "trust": 0.06,
    },
}

WEIGHTS_PROFILES: tuple[str, ...] = tuple(WEIGHTS)


def weights_for(profile: str) -> dict[str, float]:
    if profile not in WEIGHTS:
        raise ValueError(f"unknown weights profile: {profile}")
    # Only the declared component keys are allowed to carry weight.
    return {key: WEIGHTS[profile][key] for key in COMPONENT_KEYS}
