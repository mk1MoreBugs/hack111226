"""API test for the demo scenario «назначить исполнителя из подборки».

Runs against the real Postgres from compose through ``httpx.AsyncClient`` +
``ASGITransport``: assigning a performer must create the pilot (project) for the
lead, mark the lead as awarded and show the project in the performer cabinet.
"""

from __future__ import annotations

import uuid

API = "/api/v1"


def _headers(user_id: uuid.UUID) -> dict[str, str]:
    return {"x-user-id": str(user_id)}


async def test_assign_performer_creates_project_for_performer(api_data, api_client) -> None:
    lead_id = api_data["lead_id"]
    owner_id = api_data["owner_id"]
    other_id = api_data["other_id"]
    performer_id = api_data["performer_id"]
    profile_id = api_data["profile_id"]

    assigned = await api_client.post(
        f"{API}/customer/leads/{lead_id}/assign",
        json={"performer_profile_id": str(profile_id)},
        headers=_headers(owner_id),
    )
    assert assigned.status_code == 201, assigned.text
    pilot = assigned.json()
    assert pilot["lead_id"] == str(lead_id)
    assert pilot["performer_profile_id"] == str(profile_id)
    assert pilot["performer_name"] == "ООО Исполнитель"
    assert pilot["lead_title"] == api_data["lead_title"]
    assert pilot["milestones"], "пилот создан без этапов дорожной карты"
    assert pilot["escrow"]["balance_held"] == 300000
    assert pilot["escrow"]["status"] == "held"

    lead = await api_client.get(f"{API}/customer/leads/{lead_id}", headers=_headers(owner_id))
    assert lead.status_code == 200
    assert lead.json()["status"] == "awarded"

    repeated = await api_client.post(
        f"{API}/customer/leads/{lead_id}/assign",
        json={"performer_profile_id": str(profile_id)},
        headers=_headers(owner_id),
    )
    assert repeated.status_code == 409, "повторное назначение создало второго исполнителя"

    foreign = await api_client.post(
        f"{API}/customer/leads/{lead_id}/assign",
        json={"performer_profile_id": str(profile_id)},
        headers=_headers(other_id),
    )
    assert foreign.status_code == 403, "чужой заказчик назначил исполнителя"

    projects = await api_client.get(f"{API}/performer/projects", headers=_headers(performer_id))
    assert projects.status_code == 200, projects.text
    project_ids = [project["id"] for project in projects.json()]
    assert pilot["id"] in project_ids, "назначенный проект не попал в «Мои проекты»"
