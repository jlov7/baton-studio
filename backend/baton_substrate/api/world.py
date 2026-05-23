from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response

from baton_substrate.api.dependencies import require_existing_mission
import baton_substrate.db.engine as db_engine
from baton_substrate.models.world import EntityTypeSchema, WorldSnapshot
from baton_substrate.services import world_service

router = APIRouter(
    prefix="/missions/{mission_id}",
    tags=["world"],
    dependencies=[Depends(require_existing_mission)],
)


@router.get("/world", response_model=WorldSnapshot)
async def get_world(
    mission_id: str,
    response: Response,
    after: str | None = None,
    limit: int = Query(default=100, ge=1),
    version_limit: int = Query(default=50, ge=1),
) -> WorldSnapshot:
    async with db_engine.get_db() as db:
        snapshot, cursor = await world_service.get_world_snapshot_page(
            db,
            mission_id,
            after=after,
            limit=limit,
            version_limit=version_limit,
        )
        if cursor:
            response.headers["x-next-cursor"] = cursor
        return snapshot


@router.get("/types", response_model=list[EntityTypeSchema])
async def list_types(mission_id: str) -> list[EntityTypeSchema]:
    async with db_engine.get_db() as db:
        return await world_service.list_entity_types(db, mission_id)
