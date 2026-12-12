"""API tests for the matching endpoints.

Runs against a real Postgres (the ``app_test`` database created by the
``test_engine`` fixture in ``conftest.py``) through ``httpx.AsyncClient`` +
``ASGITransport``. Auth is stubbed by the ``x-user-id`` header override.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from app.modules.diagnostic.models import Lead

API = "/api/v1"


def _headers(user_id: uuid.UUID) -> dict[str, str]:
    return {"x-user-id": str(user_id)}


async def _generate(api_client, lead_id: uuid.UUID, user_id: uuid.UUID) -> dict:
    response = await api_client.post(
        f"{API}/customer/leads/{lead_id}/matchings",
        json={"weights_profile": "balanced", "force": False},
        headers=_headers(user_id),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_matching_idempotent_and_supersede(api_data, api_client, db_session) -> None:
    """Repeated POST returns the same matching; a changed lead supersedes it."""
    lead_id = api_data["lead_id"]
    owner_id = api_data["owner_id"]

    first = await _generate(api_client, lead_id, owner_id)
    second = await _generate(api_client, lead_id, owner_id)
    assert first["id"] == second["id"], "повторный POST создал дубль подборки"
    assert second["status"] == "active"

    # Change the lead budget so the snapshot hash differs, then re-generate.
    lead = await db_session.get(Lead, lead_id)
    lead.budget = Decimal("500000.00")
    await db_session.commit()

    third = await _generate(api_client, lead_id, owner_id)
    assert third["id"] != first["id"], "изменённая заявка должна создать новую подборку"

    superseded = await api_client.get(
        f"{API}/customer/matchings/{first['id']}", headers=_headers(owner_id)
    )
    assert superseded.status_code == 200
    assert superseded.json()["status"] == "superseded"


async def test_matching_acl(api_data, api_client) -> None:
    """A different customer cannot read the owner's matching."""
    lead_id = api_data["lead_id"]
    owner_id = api_data["owner_id"]
    other_id = api_data["other_id"]

    matching = await _generate(api_client, lead_id, owner_id)
    matching_id = matching["id"]

    forbidden = await api_client.get(
        f"{API}/customer/matchings/{matching_id}", headers=_headers(other_id)
    )
    assert forbidden.status_code == 403

    allowed = await api_client.get(
        f"{API}/customer/matchings/{matching_id}", headers=_headers(owner_id)
    )
    assert allowed.status_code == 200
    assert allowed.json()["id"] == matching_id
