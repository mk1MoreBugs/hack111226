import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import DemoPersona, User
from app.db.session import get_session

router = APIRouter(tags=["demo"])


class DemoPersonaRead(BaseModel):
    slug: str
    title: str
    role_slug: str
    user_id: uuid.UUID
    full_name: str


@router.get("/demo/personas", response_model=list[DemoPersonaRead])
async def list_personas(session: AsyncSession = Depends(get_session)) -> list[DemoPersonaRead]:
    result = await session.execute(select(DemoPersona).order_by(DemoPersona.created_at))
    personas = list(result.scalars())
    output: list[DemoPersonaRead] = []
    for persona in personas:
        user = await session.get(User, persona.user_id)
        output.append(
            DemoPersonaRead(
                slug=persona.slug,
                title=persona.title,
                role_slug=persona.role_slug,
                user_id=persona.user_id,
                full_name=user.full_name if user else "",
            )
        )
    return output
