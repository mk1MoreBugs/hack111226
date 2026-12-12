import uuid

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import PermissionDeniedError
from app.core.models import DemoPersona, User
from app.db.session import get_session


async def get_current_user(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> User:
    """Resolve the demo persona (header) or a direct user id into a seeded real user."""
    user_id_header = request.headers.get("x-user-id")
    persona = request.headers.get("x-demo-persona")

    user: User | None = None
    if user_id_header:
        user = await session.get(User, uuid.UUID(user_id_header))
    elif persona:
        result = await session.execute(select(DemoPersona).where(DemoPersona.slug == persona))
        demo = result.scalar_one_or_none()
        if demo is None:
            raise PermissionDeniedError(f"Unknown demo persona: {persona}")
        user = await session.get(User, demo.user_id)

    if user is None:
        raise PermissionDeniedError("Missing X-Demo-Persona or X-User-Id header")
    return user
