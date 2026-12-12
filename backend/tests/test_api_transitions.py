"""API tests for the demo scenario «взять заявку в работу и завершить внедрение».

Runs against the real Postgres from compose through ``httpx.AsyncClient`` +
``ASGITransport``: после назначения исполнителя ЛПР нажимает «В работу», затем
«Завершено» — этапы закрываются, а остаток эскроу выплачивается одним RELEASE.
"""

from __future__ import annotations

import uuid

API = "/api/v1"


def _headers(user_id: uuid.UUID) -> dict[str, str]:
    return {"x-user-id": str(user_id)}


async def _assign(api_client, api_data: dict) -> dict:
    response = await api_client.post(
        f"{API}/customer/leads/{api_data['lead_id']}/assign",
        json={"performer_profile_id": str(api_data["profile_id"])},
        headers=_headers(api_data["owner_id"]),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_start_and_complete_implementation_flow(api_client, api_data) -> None:
    """Демо-путь ЛПР: «В работу» → «Завершено», повторные клики идемпотентны."""
    pilot = await _assign(api_client, api_data)
    pilot_id = pilot["id"]
    lead_id = api_data["lead_id"]
    owner_id = api_data["owner_id"]
    assert pilot["status"] == "sandbox_ready"

    started = await api_client.post(
        f"{API}/customer/leads/{lead_id}/start", headers=_headers(owner_id)
    )
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "in_pilot"
    assert started.json()["lead_id"] == str(lead_id)

    lead = await api_client.get(f"{API}/customer/leads/{lead_id}", headers=_headers(owner_id))
    assert lead.status_code == 200
    assert lead.json()["status"] == "in_pilot"

    repeated_start = await api_client.post(
        f"{API}/customer/leads/{lead_id}/start", headers=_headers(owner_id)
    )
    assert repeated_start.status_code == 200, "повторный клик «В работу» не должен падать"
    assert repeated_start.json()["status"] == "in_pilot"

    completed = await api_client.post(
        f"{API}/customer/pilots/{pilot_id}/complete", headers=_headers(owner_id)
    )
    assert completed.status_code == 200, completed.text
    body = completed.json()
    assert body["status"] == "completed"
    assert body["escrow"]["balance_held"] == 0
    assert body["escrow"]["status"] == "settled"
    assert body["milestones"], "у пилота нет этапов"
    assert all(m["status"] == "released" for m in body["milestones"])

    release_key = f"RELEASE:pilot:{pilot_id}"
    releases = [e for e in body["ledger"] if e["idempotency_key"] == release_key]
    assert len(releases) == 1, "остаток эскроу должен освобождаться одним траншем"
    assert releases[0]["operation"] == "RELEASE"
    assert releases[0]["amount"] == 300000
    assert releases[0]["reference"]["reason"] == "implementation_completed"

    lead = await api_client.get(f"{API}/customer/leads/{lead_id}", headers=_headers(owner_id))
    assert lead.json()["status"] == "closed"

    repeated_complete = await api_client.post(
        f"{API}/customer/pilots/{pilot_id}/complete", headers=_headers(owner_id)
    )
    assert repeated_complete.status_code == 200, "повторный клик «Завершено» не должен падать"
    repeated_body = repeated_complete.json()
    assert repeated_body["status"] == "completed"
    repeated_releases = [e for e in repeated_body["ledger"] if e["idempotency_key"] == release_key]
    assert len(repeated_releases) == 1, "повторное завершение продублировало транш"
    assert repeated_body["escrow"]["balance_held"] == 0


async def test_start_without_performer_returns_404(api_client, api_data) -> None:
    """Без выбранного исполнителя кнопка «В работу» даёт 404, а не пустой пилот."""
    response = await api_client.post(
        f"{API}/customer/leads/{api_data['lead_id']}/start",
        headers=_headers(api_data["owner_id"]),
    )
    assert response.status_code == 404, response.text

    missing = await api_client.post(
        f"{API}/customer/leads/{uuid.uuid4()}/start", headers=_headers(api_data["owner_id"])
    )
    assert missing.status_code == 404, missing.text


async def test_complete_sandbox_ready_pilot_returns_409(api_client, api_data) -> None:
    """Завершить можно только внедрение в работе: sandbox_ready — конфликт."""
    pilot = await _assign(api_client, api_data)
    response = await api_client.post(
        f"{API}/customer/pilots/{pilot['id']}/complete",
        headers=_headers(api_data["owner_id"]),
    )
    assert response.status_code == 409, response.text


async def test_foreign_customer_cannot_start_or_complete(api_client, api_data) -> None:
    """Чужой ЛПР не видит ни заявку, ни внедрение — обе кнопки дают 403."""
    pilot = await _assign(api_client, api_data)
    other_id = api_data["other_id"]

    started = await api_client.post(
        f"{API}/customer/leads/{api_data['lead_id']}/start", headers=_headers(other_id)
    )
    assert started.status_code == 403, started.text

    completed = await api_client.post(
        f"{API}/customer/pilots/{pilot['id']}/complete", headers=_headers(other_id)
    )
    assert completed.status_code == 403, completed.text
