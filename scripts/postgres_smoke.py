from __future__ import annotations

import asyncio
import json
import os

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from baton_substrate.db.schema import BatonStateRow, EventRow
from baton_substrate.event_taxonomy import EventTypes
from baton_substrate.services import baton_service, mission_service


async def _claim(
    factory: async_sessionmaker,
    mission_id: str,
    actor_id: str,
) -> None:
    async with factory() as session:
        await baton_service.claim(session, mission_id, actor_id, lease_ms=20_000)
        await session.commit()


async def main() -> None:
    database_url = os.environ["BATON_DATABASE_URL"]
    engine = create_async_engine(database_url, pool_size=8, max_overflow=0)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async with factory() as session:
        mission = await mission_service.create_mission(
            session,
            title="Postgres row lock smoke",
            goal="Prove concurrent baton claims serialize under Postgres row locks.",
            energy_budget=100,
        )
        await session.commit()
    mission_id = mission.mission_id

    actor_ids = [f"pg-agent-{index}" for index in range(8)]
    await asyncio.gather(*[_claim(factory, mission_id, actor_id) for actor_id in actor_ids])

    async with factory() as session:
        baton = (
            await session.execute(
                select(BatonStateRow).where(BatonStateRow.mission_id == mission_id)
            )
        ).scalar_one()
        event_rows = (
            (
                await session.execute(
                    select(EventRow).where(
                        EventRow.mission_id == mission_id,
                        EventRow.type.in_([EventTypes.BATON_CLAIMED, EventTypes.BATON_QUEUED]),
                    )
                )
            )
            .scalars()
            .all()
        )

    queue = json.loads(baton.queue_json)
    holders_and_queue = [baton.holder_actor_id, *queue]
    if set(holders_and_queue) != set(actor_ids):
        raise RuntimeError(f"Baton holder/queue mismatch: {holders_and_queue}")
    if len(holders_and_queue) != len(actor_ids):
        raise RuntimeError(f"Duplicate baton actors detected: {holders_and_queue}")
    if len(event_rows) != len(actor_ids):
        raise RuntimeError(f"Expected {len(actor_ids)} baton events, got {len(event_rows)}")

    await engine.dispose()
    print(f"Postgres smoke passed for {mission_id}: holder={baton.holder_actor_id} queue={queue}")


if __name__ == "__main__":
    asyncio.run(main())
