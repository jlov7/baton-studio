from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from baton_substrate.api.observability import traced_async
from baton_substrate.config import settings
from baton_substrate.db.schema import AgentRow, EnergyAccountRow
from baton_substrate.event_taxonomy import EventTypes
from baton_substrate.models.agent import AgentDetail
from baton_substrate.models.common import Actor
from baton_substrate.services import event_service


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def register(
    db: AsyncSession,
    mission_id: str,
    actor_id: str,
    display_name: str = "",
    role: str = "agent",
) -> AgentDetail:
    now = _now()
    result = await db.execute(
        select(AgentRow).where(
            AgentRow.mission_id == mission_id,
            AgentRow.actor_id == actor_id,
        )
    )
    row = result.scalar_one_or_none()
    if row:
        row.display_name = display_name or actor_id
        row.role = role
        row.last_seen_at = now
        row.status = "active"
    else:
        row = AgentRow(
            mission_id=mission_id,
            actor_id=actor_id,
            display_name=display_name or actor_id,
            role=role,
            joined_at=now,
            last_seen_at=now,
            status="active",
        )
        db.add(row)
    await db.flush()
    actor = Actor(actor_id=actor_id, actor_type="agent", display_name=display_name or actor_id)
    await event_service.emit(
        db,
        mission_id,
        EventTypes.AGENT_JOINED,
        actor,
        {"role": role},
    )
    return AgentDetail(
        actor_id=actor_id,
        display_name=display_name or actor_id,
        role=role,
        joined_at=now,
        last_seen_at=now,
        status="active",
        energy_balance=0,
    )


@traced_async("service.agent.list_agents")
async def list_agents(
    db: AsyncSession,
    mission_id: str,
    *,
    after: str | None = None,
    limit: int = 100,
) -> tuple[list[AgentDetail], str | None]:
    limit = max(1, min(limit, settings.collection_page_limit_max))
    stmt = select(AgentRow).where(AgentRow.mission_id == mission_id)
    if after:
        stmt = stmt.where(AgentRow.actor_id > after)
    result = await db.execute(stmt.order_by(AgentRow.actor_id).limit(limit + 1))
    rows = list(result.scalars().all())
    cursor: str | None = None
    if len(rows) > limit:
        rows = rows[:limit]
        cursor = rows[-1].actor_id

    actor_ids = [r.actor_id for r in rows]
    balances: dict[str, int] = {}
    if actor_ids:
        balance_result = await db.execute(
            select(EnergyAccountRow).where(
                EnergyAccountRow.mission_id == mission_id,
                EnergyAccountRow.actor_id.in_(actor_ids),
            )
        )
        balances = {r.actor_id: r.balance for r in balance_result.scalars().all()}
    return [
        AgentDetail(
            actor_id=r.actor_id,
            display_name=r.display_name,
            role=r.role,
            joined_at=r.joined_at,
            last_seen_at=r.last_seen_at,
            status=r.status,
            energy_balance=balances.get(r.actor_id, 0),
        )
        for r in rows
    ], cursor


async def touch(db: AsyncSession, mission_id: str, actor_id: str) -> None:
    result = await db.execute(
        select(AgentRow).where(
            AgentRow.mission_id == mission_id,
            AgentRow.actor_id == actor_id,
        )
    )
    row = result.scalar_one_or_none()
    if row:
        row.last_seen_at = _now()
        await db.flush()
