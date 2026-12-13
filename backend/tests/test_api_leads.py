"""API test for the demo scenario «исполнитель видит задачи всех заказчиков».

Проверяет, что кабинет исполнителя получает активные задачи (published, matching,
awarded, in_pilot) всех заказчиков, а не только одного, и не получает черновики.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from app.core.models import Organization
from app.modules.diagnostic.models import Lead

API = "/api/v1"


def _headers(user_id: uuid.UUID) -> dict[str, str]:
    return {"x-user-id": str(user_id)}


async def test_performer_feed_contains_active_leads_from_every_customer(
    api_data, api_client, db_session
) -> None:
    """Активные задачи всех заказчиков видны в ленте исполнителя."""
    owner_id = api_data["owner_id"]
    other_id = api_data["other_id"]
    performer_id = api_data["performer_id"]

    other_org = Organization(name="ООО Второй заказчик", inn="7700000003", type="customer")
    db_session.add(other_org)
    await db_session.flush()

    db_session.add_all(
        [
            Lead(
                customer_organization_id=other_org.id,
                customer_user_id=other_id,
                status="published",
                title="Опубликованная задача второго заказчика",
                industry="ритейл",
                pain="Второй заказчик публикует свою задачу.",
                budget=Decimal("150000.00"),
                constraints={},
                baseline={},
                target_kpis=[],
                diagnostic_profile={},
                generated_by="test",
            ),
            Lead(
                customer_organization_id=api_data["customer_org_id"],
                customer_user_id=owner_id,
                status="matching",
                title="Задача первого заказчика в подборе",
                industry="финтех",
                pain="Первый заказчик уже сформировал подборку.",
                budget=Decimal("200000.00"),
                constraints={},
                baseline={},
                target_kpis=[],
                diagnostic_profile={},
                generated_by="test",
            ),
            Lead(
                customer_organization_id=other_org.id,
                customer_user_id=other_id,
                status="awarded",
                title="Задача второго заказчика с исполнителем",
                industry="ритейл",
                pain="Исполнитель уже назначен.",
                budget=Decimal("250000.00"),
                constraints={},
                baseline={},
                target_kpis=[],
                diagnostic_profile={},
                generated_by="test",
            ),
            Lead(
                customer_organization_id=other_org.id,
                customer_user_id=other_id,
                status="draft",
                title="Черновик второго заказчика",
                industry="ритейл",
                pain="Черновик не должен попадать в ленту исполнителя.",
                budget=Decimal("100000.00"),
                constraints={},
                baseline={},
                target_kpis=[],
                diagnostic_profile={},
                generated_by="test",
            ),
        ]
    )
    await db_session.commit()

    response = await api_client.get(f"{API}/performer/leads", headers=_headers(performer_id))
    assert response.status_code == 200, response.text

    leads = response.json()
    titles = {lead["title"] for lead in leads}

    assert api_data["lead_title"] in titles, "опубликованная задача первого заказчика не видна"
    assert "Опубликованная задача второго заказчика" in titles, "задача другого заказчика не видна"
    assert "Задача первого заказчика в подборе" in titles, "задача в статусе matching не видна"
    assert "Задача второго заказчика с исполнителем" in titles, "задача в статусе awarded не видна"
    assert "Черновик второго заказчика" not in titles, "черновик попал в ленту исполнителя"


async def test_customer_edits_draft_tz_in_saved_lead(
    api_data, api_client, db_session
) -> None:
    """Сценарий демо: заказчик открывает черновик и правит в нём «Черновик ТЗ»."""
    draft = Lead(
        customer_organization_id=api_data["customer_org_id"],
        customer_user_id=api_data["owner_id"],
        status="draft",
        title="Черновик с правкой ТЗ",
        industry="ритейл",
        pain="Заказчик хочет уточнить ТЗ перед публикацией.",
        budget=Decimal("120000.00"),
        constraints={},
        baseline={},
        target_kpis=[],
        diagnostic_profile={"draft_tz": "Старый текст ТЗ", "industry": "ритейл"},
        generated_by="ai_stub",
    )
    db_session.add(draft)
    await db_session.commit()

    response = await api_client.patch(
        f"{API}/customer/leads/{draft.id}",
        headers=_headers(api_data["owner_id"]),
        json={"draft_tz": "Новый текст ТЗ из модалки заявки"},
    )

    assert response.status_code == 200, response.text
    profile = response.json()["diagnostic_profile"]
    assert profile["draft_tz"] == "Новый текст ТЗ из модалки заявки"
    assert profile["industry"] == "ритейл", "правка ТЗ затёрла остальной профиль заявки"
