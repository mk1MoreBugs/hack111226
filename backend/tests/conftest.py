"""Shared pytest fixtures.

Two groups live here:

* pure engine fixtures (``dataset``/``candidates``/``engine``) used by the
  deterministic golden-set and component unit tests — no database required;
* the isolated test-database fixtures used by the API tests (real Postgres from
  compose, exercised through ``httpx.AsyncClient`` + ``ASGITransport``).
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from decimal import Decimal

import asyncpg
import pytest
import pytest_asyncio
from fastapi import Request
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.errors import PermissionDeniedError
from app.core.models import Organization, OrganizationMember, PerformerProfile, User
from app.core.outbox import Outbox, outbox_var
from app.core.security import get_current_user
from app.db.base import Base
from app.db.session import get_session
from app.main import app as fastapi_app
from app.modules.diagnostic.models import Lead
from app.modules.matching.infra.engine import RuleHybridEngine
from tests import helpers

TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5433/app_test"
# asyncpg.connect() expects a plain ``postgresql://`` DSN (no ``+asyncpg`` driver).
ADMIN_DATABASE_URL = "postgresql://postgres:postgres@localhost:5433/postgres"

# ---------------------------------------------------------------------------
# Pure engine fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def dataset() -> dict:
    return helpers.load_dataset()


@pytest.fixture(scope="session")
def candidates(dataset: dict) -> list:
    return helpers.build_candidates(dataset)


@pytest.fixture(scope="session")
def engine() -> RuleHybridEngine:
    return RuleHybridEngine()


# ---------------------------------------------------------------------------
# Test database fixtures (API tests only)
# ---------------------------------------------------------------------------


async def _ensure_test_database() -> None:
    conn = await asyncpg.connect(ADMIN_DATABASE_URL)
    try:
        exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", "app_test")
        if not exists:
            await conn.execute("CREATE DATABASE app_test")
    finally:
        await conn.close()


@pytest_asyncio.fixture
async def test_engine():
    await _ensure_test_database()
    engine = create_async_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    async with engine.begin() as conn:
        # Importing app.main registers every ORM model, so metadata is complete.
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncIterator[AsyncSession]:
    sessionmaker = async_sessionmaker(test_engine, expire_on_commit=False)
    async with sessionmaker() as session:
        yield session


@pytest_asyncio.fixture
async def api_data(db_session: AsyncSession) -> dict:
    owner = User(full_name="Заказчик Тест", email="owner@test.ru")
    other = User(full_name="Чужой Заказчик", email="other@test.ru")
    performer = User(full_name="Исполнитель Тест", email="performer@test.ru")
    db_session.add_all([owner, other, performer])
    await db_session.flush()

    customer_org = Organization(name="ООО Заказчик", inn="7700000001", type="customer")
    performer_org = Organization(name="ООО Исполнитель", inn="7700000002", type="performer")
    db_session.add_all([customer_org, performer_org])
    await db_session.flush()

    db_session.add_all(
        [
            OrganizationMember(organization_id=customer_org.id, user_id=owner.id),
            OrganizationMember(organization_id=performer_org.id, user_id=performer.id),
        ]
    )
    await db_session.flush()

    lead = Lead(
        customer_organization_id=customer_org.id,
        customer_user_id=owner.id,
        status="published",
        title="Автоматизация подготовки КП из каталога и прайса",
        industry="оптовая торговля",
        pain="Менеджеры вручную собирают коммерческие предложения.",
        budget=Decimal("300000.00"),
        constraints={"systems": ["amoCRM"]},
        baseline={},
        target_kpis=[],
        diagnostic_profile={"draft_tz": "Автоматизировать подготовку КП из прайса"},
        generated_by="manual",
    )
    db_session.add(lead)
    await db_session.flush()

    profile = PerformerProfile(
        organization_id=performer_org.id,
        headline="Внедрение ИИ-агентов подготовки КП",
        capabilities={
            "industries": ["оптовая торговля"],
            "business_tasks": ["автоматизация коммерческих предложений"],
            "ai_capabilities": ["Агент коммерческого предложения"],
            "department": "Продажи",
            "languages": ["ru"],
            "pricing": {
                "minimum_full_project_budget_rub": 260000,
                "typical_full_project_budget_range": {"min": 260000, "max": 400000},
                "paid_pilot_budget_range": {"min": 30000, "max": 60000},
            },
            "availability": {
                "as_of": "2026-12-11",
                "status": "available",
                "earliest_start_date": "2026-12-14",
                "hours_per_week_after_start": 25,
            },
            "verification": {"real_status": "not_verified"},
            "communication": {"usual_response_business_hours": 4},
            "search_text": "подготовка коммерческих предложений из каталога и прайса",
            "about": "Настраивает процесс подготовки КП.",
        },
        verified=True,
    )
    db_session.add(profile)
    await db_session.commit()

    return {
        "owner_id": owner.id,
        "other_id": other.id,
        "performer_id": performer.id,
        "customer_org_id": customer_org.id,
        "performer_org_id": performer_org.id,
        "profile_id": profile.id,
        "lead_id": lead.id,
        "lead_title": lead.title,
    }


@pytest_asyncio.fixture
async def api_client(test_engine) -> AsyncIterator[AsyncClient]:
    sessionmaker = async_sessionmaker(test_engine, expire_on_commit=False)

    async def override_get_session() -> AsyncIterator[AsyncSession]:
        async with sessionmaker() as session:
            token = outbox_var.set(Outbox(session))
            try:
                yield session
            finally:
                outbox_var.reset(token)

    async def override_get_current_user(request: Request) -> User:
        header = request.headers.get("x-user-id")
        if not header:
            raise PermissionDeniedError("Missing X-User-Id header")
        async with sessionmaker() as session:
            user = await session.get(User, uuid.UUID(header))
        if user is None:
            raise PermissionDeniedError("Unknown user")
        return user

    fastapi_app.dependency_overrides[get_session] = override_get_session
    fastapi_app.dependency_overrides[get_current_user] = override_get_current_user
    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    fastapi_app.dependency_overrides.clear()
