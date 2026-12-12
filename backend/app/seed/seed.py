from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import (
    DemoPersona,
    MentorMenteeLink,
    Organization,
    OrganizationMember,
    PerformerProfile,
    Role,
    User,
    UserRole,
)
from app.modules.learning.models import LearningCard
from app.modules.sandbox.models import SandboxDataset

ROLES = [
    ("customer_decision_maker", "ЛПР"),
    ("performer", "Исполнитель"),
    ("mentor", "Наставник"),
    ("mentee", "Стажёр"),
    ("operator", "Оператор"),
]


async def run_seed(session: AsyncSession) -> None:
    existing = (
        await session.execute(select(User).where(User.email == "smirnov@acme.ru"))
    ).scalar_one_or_none()
    if existing is not None:
        print("Seed already applied, skipping")
        return

    roles = {}
    for slug, title in ROLES:
        role = Role(slug=slug, title=title)
        session.add(role)
        roles[slug] = role
    await session.flush()

    acme = Organization(name="Акме Ритейл", inn="7701000001", type="customer")
    vector = Organization(name="ИИ Студия «Вектор»", inn="7702000002", type="performer")
    platform = Organization(name="Платформа", inn="7703000003", type="platform")
    session.add_all([acme, vector, platform])
    await session.flush()

    ivan = User(email="smirnov@acme.ru", full_name="Иван Смирнов")
    maria = User(email="kovaleva@vector.ai", full_name="Мария Ковалёва")
    petr = User(email="mentor@vector.ai", full_name="Пётр Наставников")
    anna = User(email="mentee@vector.ai", full_name="Анна Стажёрова")
    olga = User(email="operator@platform.ai", full_name="Ольга Операторова")
    session.add_all([ivan, maria, petr, anna, olga])
    await session.flush()

    session.add_all(
        [
            UserRole(user_id=ivan.id, role_id=roles["customer_decision_maker"].id),
            UserRole(user_id=maria.id, role_id=roles["performer"].id),
            UserRole(user_id=petr.id, role_id=roles["mentor"].id),
            UserRole(user_id=anna.id, role_id=roles["mentee"].id),
            UserRole(user_id=olga.id, role_id=roles["operator"].id),
        ]
    )
    session.add_all(
        [
            OrganizationMember(
                organization_id=acme.id, user_id=ivan.id, position="Директор по инновациям"
            ),
            OrganizationMember(
                organization_id=vector.id, user_id=maria.id, position="Руководитель ИИ-продуктов"
            ),
            OrganizationMember(organization_id=vector.id, user_id=petr.id, position="Наставник"),
            OrganizationMember(organization_id=vector.id, user_id=anna.id, position="Стажёр"),
            OrganizationMember(
                organization_id=platform.id, user_id=olga.id, position="Оператор платформы"
            ),
        ]
    )

    session.add(
        PerformerProfile(
            organization_id=vector.id,
            headline="Компьютерное зрение и NLP для ритейла и финтеха",
            capabilities={
                "industries": ["retail", "fintech"],
                "data_formats": ["csv", "jsonl", "api"],
                "delivery_modes": ["company", "mentor_mentee"],
                "verified_cases": 2,
            },
            verified=True,
        )
    )

    session.add(
        MentorMenteeLink(
            mentor_user_id=petr.id,
            mentee_user_id=anna.id,
            organization_id=vector.id,
            status="active",
        )
    )

    session.add_all(
        [
            DemoPersona(
                slug="decision_maker",
                title="ЛПР (Заказчик)",
                user_id=ivan.id,
                role_slug="customer_decision_maker",
                meta={},
            ),
            DemoPersona(
                slug="performer",
                title="Исполнитель",
                user_id=maria.id,
                role_slug="performer",
                meta={},
            ),
            DemoPersona(
                slug="mentor_mentee",
                title="Наставник + Стажёр",
                user_id=petr.id,
                role_slug="mentor",
                meta={"mentee_user_id": str(anna.id)},
            ),
            DemoPersona(
                slug="operator",
                title="Оператор платформы",
                user_id=olga.id,
                role_slug="operator",
                meta={},
            ),
        ]
    )

    session.add_all(
        [
            LearningCard(
                title="Как сформулировать боль и ожидаемый эффект",
                body="Опишите процесс, текущие метрики и целевой эффект в измеримых величинах.",
                industry=None,
                stage="diagnosis",
                tags=["бриф"],
            ),
            LearningCard(
                title="Подготовка данных для песочницы",
                body="Обезличьте данные, приведите к JSONL/CSV и зафиксируйте схему.",
                industry="retail",
                stage="sandbox",
                tags=["данные"],
            ),
            LearningCard(
                title="Метрики качества: F1 и полнота",
                body="Фиксируйте план/факт по F1, recall и задержке до запуска.",
                industry=None,
                stage="sandbox",
                tags=["метрики"],
            ),
            LearningCard(
                title="Режим суфлёра: ИИ + человек",
                body="Наставник ревьюит ответы модели, стажёр собирает ошибки.",
                industry=None,
                stage="pilot",
                tags=["наставник"],
            ),
            LearningCard(
                title="Пилот в финтехе: комплаенс",
                body="Проверьте 152-ФЗ и обезличивание персональных данных.",
                industry="fintech",
                stage="pilot",
                tags=["комплаенс"],
            ),
            LearningCard(
                title="Приёмка KPI: план/факт",
                body="Зафиксируйте план и факт по каждому KPI и подпишите приёмку.",
                industry=None,
                stage="kpi",
                tags=["приёмка"],
            ),
        ]
    )

    session.add_all(
        [
            SandboxDataset(
                title="Обезличенный датасет розничной торговли",
                industry="retail",
                kind="industry",
                schema={"required": ["records"], "type": "object"},
                metrics_spec={
                    "kpis": [
                        {"code": "f1", "name": "Точность", "target": 0.9, "unit": "f1"},
                        {"code": "latency", "name": "Задержка", "target": 500, "unit": "ms"},
                    ]
                },
                is_anonymized=True,
                source="seed",
            ),
            SandboxDataset(
                title="Тестовый датасет поддержки клиентов",
                industry="fintech",
                kind="test",
                schema={"required": ["records"], "type": "object"},
                metrics_spec={
                    "kpis": [
                        {"code": "recall", "name": "Полнота", "target": 0.85, "unit": "recall"},
                        {"code": "latency", "name": "Задержка", "target": 400, "unit": "ms"},
                    ]
                },
                is_anonymized=True,
                source="seed",
            ),
            SandboxDataset(
                title="Синтетический датасет обращений",
                industry="retail",
                kind="synthetic",
                schema={"required": ["records"], "type": "object"},
                metrics_spec={
                    "kpis": [{"code": "f1", "name": "Точность", "target": 0.9, "unit": "f1"}]
                },
                is_anonymized=True,
                source="seed",
            ),
        ]
    )

    await session.commit()
    print("Seed applied")
