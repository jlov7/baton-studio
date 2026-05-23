from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response

from baton_substrate.api.dependencies import require_existing_mission
import baton_substrate.db.engine as db_engine
from baton_substrate.models.causal import (
    AddEdgeRequest,
    AddEdgeResponse,
    CausalGraphSnapshot,
)
from baton_substrate.services import causal_service

router = APIRouter(
    prefix="/missions/{mission_id}/causal",
    tags=["causal"],
    dependencies=[Depends(require_existing_mission)],
)


@router.post("/edge", response_model=AddEdgeResponse)
async def add_edge(mission_id: str, req: AddEdgeRequest) -> AddEdgeResponse:
    async with db_engine.get_db() as db:
        return await causal_service.add_edge(
            db,
            mission_id,
            req.actor_id,
            req.from_id,
            req.to_id,
            req.type,
            req.metadata,
        )


@router.get("/graph", response_model=CausalGraphSnapshot)
async def get_graph(
    mission_id: str,
    response: Response,
    node_after: str | None = None,
    edge_after: str | None = None,
    node_limit: int = Query(default=100, ge=1),
    edge_limit: int = Query(default=100, ge=1),
) -> CausalGraphSnapshot:
    async with db_engine.get_db() as db:
        graph, node_cursor, edge_cursor = await causal_service.get_graph_page(
            db,
            mission_id,
            node_after=node_after,
            edge_after=edge_after,
            node_limit=node_limit,
            edge_limit=edge_limit,
        )
        if node_cursor:
            response.headers["x-next-node-cursor"] = node_cursor
        if edge_cursor:
            response.headers["x-next-edge-cursor"] = edge_cursor
        return graph
