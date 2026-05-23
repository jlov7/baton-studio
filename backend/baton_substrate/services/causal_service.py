from __future__ import annotations

import json
import uuid
from collections import defaultdict, deque
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from baton_substrate.api.observability import traced_async
from baton_substrate.config import settings
from baton_substrate.db.schema import CausalEdgeRow, CausalNodeRow
from baton_substrate.event_taxonomy import EventTypes
from baton_substrate.models.causal import (
    AddEdgeResponse,
    CausalEdgeDetail,
    CausalGraphSnapshot,
    CausalNodeDetail,
)
from baton_substrate.models.common import Actor
from baton_substrate.services import event_service


async def ensure_node(
    db: AsyncSession,
    mission_id: str,
    node_id: str,
    node_type: str = "entity",
    label: str = "",
    metadata: dict[str, Any] | None = None,
) -> None:
    result = await db.execute(
        select(CausalNodeRow).where(
            CausalNodeRow.mission_id == mission_id,
            CausalNodeRow.node_id == node_id,
        )
    )
    if result.scalar_one_or_none():
        return
    row = CausalNodeRow(
        mission_id=mission_id,
        node_id=node_id,
        node_type=node_type,
        label=label or node_id,
        metadata_json=json.dumps(metadata or {}),
        status="valid",
    )
    db.add(row)
    await db.flush()


async def add_edge(
    db: AsyncSession,
    mission_id: str,
    actor_id: str,
    from_id: str,
    to_id: str,
    edge_type: str,
    metadata: dict[str, Any] | None = None,
) -> AddEdgeResponse:
    await ensure_node(db, mission_id, from_id)
    await ensure_node(db, mission_id, to_id)

    edge_id = f"edg_{uuid.uuid4().hex[:12]}"
    row = CausalEdgeRow(
        mission_id=mission_id,
        edge_id=edge_id,
        from_id=from_id,
        to_id=to_id,
        edge_type=edge_type,
        metadata_json=json.dumps(metadata or {}),
    )
    db.add(row)
    await db.flush()

    actor = Actor(actor_id=actor_id, actor_type="agent", display_name=actor_id)
    await event_service.emit(
        db,
        mission_id,
        EventTypes.CAUSAL_EDGE_ADDED,
        actor,
        {"edge_id": edge_id, "from": from_id, "to": to_id, "type": edge_type},
    )

    return AddEdgeResponse(edge_id=edge_id)


async def get_graph(db: AsyncSession, mission_id: str) -> CausalGraphSnapshot:
    graph, _node_cursor, _edge_cursor = await get_graph_page(db, mission_id)
    return graph


@traced_async("service.causal.get_graph_page")
async def get_graph_page(
    db: AsyncSession,
    mission_id: str,
    *,
    node_after: str | None = None,
    edge_after: str | None = None,
    node_limit: int = 100,
    edge_limit: int = 100,
) -> tuple[CausalGraphSnapshot, str | None, str | None]:
    node_limit = max(1, min(node_limit, settings.collection_page_limit_max))
    edge_limit = max(1, min(edge_limit, settings.collection_page_limit_max))
    node_stmt = select(CausalNodeRow).where(CausalNodeRow.mission_id == mission_id)
    if node_after:
        node_stmt = node_stmt.where(CausalNodeRow.node_id > node_after)
    node_result = await db.execute(node_stmt.order_by(CausalNodeRow.node_id).limit(node_limit + 1))
    edge_stmt = select(CausalEdgeRow).where(CausalEdgeRow.mission_id == mission_id)
    if edge_after:
        edge_stmt = edge_stmt.where(CausalEdgeRow.edge_id > edge_after)
    edge_result = await db.execute(edge_stmt.order_by(CausalEdgeRow.edge_id).limit(edge_limit + 1))
    node_rows = list(node_result.scalars().all())
    edge_rows = list(edge_result.scalars().all())
    node_cursor: str | None = None
    edge_cursor: str | None = None
    if len(node_rows) > node_limit:
        node_rows = node_rows[:node_limit]
        node_cursor = node_rows[-1].node_id
    if len(edge_rows) > edge_limit:
        edge_rows = edge_rows[:edge_limit]
        edge_cursor = edge_rows[-1].edge_id
    nodes = [
        CausalNodeDetail(
            node_id=n.node_id,
            node_type=n.node_type,
            label=n.label,
            metadata=json.loads(n.metadata_json),
            status=n.status,
        )
        for n in node_rows
    ]
    edges = [
        CausalEdgeDetail(
            edge_id=e.edge_id,
            from_id=e.from_id,
            to_id=e.to_id,
            edge_type=e.edge_type,
            metadata=json.loads(e.metadata_json),
        )
        for e in edge_rows
    ]
    return (
        CausalGraphSnapshot(mission_id=mission_id, nodes=nodes, edges=edges),
        node_cursor,
        edge_cursor,
    )


async def invalidate_downstream(
    db: AsyncSession,
    mission_id: str,
    start_node_id: str,
    actor_id: str,
) -> list[str]:
    edge_result = await db.execute(
        select(CausalEdgeRow).where(CausalEdgeRow.mission_id == mission_id)
    )
    edges = edge_result.scalars().all()

    adjacency: dict[str, list[str]] = defaultdict(list)
    for e in edges:
        adjacency[e.from_id].append(e.to_id)

    visited: set[str] = set()
    queue: deque[str] = deque([start_node_id])
    invalidated: list[str] = []

    while queue:
        current = queue.popleft()
        if current in visited:
            continue
        visited.add(current)
        if current != start_node_id:
            invalidated.append(current)
        for neighbor in adjacency.get(current, []):
            if neighbor not in visited:
                queue.append(neighbor)

    if invalidated:
        for node_id in invalidated:
            node_result = await db.execute(
                select(CausalNodeRow).where(
                    CausalNodeRow.mission_id == mission_id,
                    CausalNodeRow.node_id == node_id,
                )
            )
            node = node_result.scalar_one_or_none()
            if node:
                node.status = "stale"
        await db.flush()

        actor = Actor(actor_id=actor_id, actor_type="agent", display_name=actor_id)
        await event_service.emit(
            db,
            mission_id,
            EventTypes.CAUSAL_INVALIDATED,
            actor,
            {"source": start_node_id, "invalidated": invalidated},
        )

    return invalidated
