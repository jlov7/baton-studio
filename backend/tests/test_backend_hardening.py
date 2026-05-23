from __future__ import annotations

import asyncio
import base64
import io
import json
import re
import zipfile
from datetime import datetime, timezone
from importlib import resources

import pytest
from httpx import AsyncClient
from jsonschema import Draft202012Validator
from sqlalchemy import inspect
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlalchemy.ext.asyncio import create_async_engine

from baton_substrate.api.security import _token_from_subprotocol
from baton_substrate.config import settings
from baton_substrate.db.schema import EnergyAccountRow, EntityRow, EventRow, MissionRow, PatchRow
from baton_substrate.event_taxonomy import EventTypes
from baton_substrate.models.common import Actor
from baton_substrate.services import event_service, export_service, world_service


async def _create_mission(
    client: AsyncClient,
    title: str = "Hardening",
    energy_budget: int = 5,
) -> str:
    response = await client.post(
        "/missions",
        json={"title": title, "energy_budget": energy_budget},
    )
    assert response.status_code == 200
    return str(response.json()["mission_id"])


async def _register_evidence_type(mission_id: str) -> None:
    import baton_substrate.db.engine as db_engine

    async with db_engine.get_db() as db:
        await world_service.register_entity_type(
            db,
            mission_id,
            "Evidence",
            json_schema={
                "type": "object",
                "properties": {"claim": {"type": "string"}},
                "required": ["claim"],
            },
            invariants=[{"rule": "required_fields", "fields": ["claim"], "severity": "hard"}],
        )


def _mission_pack_zip(pack: dict[str, object]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("mission_pack.json", json.dumps(pack))
    return buffer.getvalue()


def _minimal_pack(mission_id: str = "mis_import") -> dict[str, object]:
    now = datetime.now(timezone.utc).isoformat()
    return {
        "schema_version": 1,
        "mission": {
            "mission_id": mission_id,
            "created_at": now,
            "title": "Import",
            "goal": "",
            "energy_budget": 10,
            "status": "exported",
        },
    }


async def test_child_routes_return_404_for_unknown_mission(api_client: AsyncClient) -> None:
    world_response = await api_client.get("/missions/missing/world")
    baton_response = await api_client.post(
        "/missions/missing/baton/claim",
        json={"actor_id": "atlas"},
    )

    assert world_response.status_code == 404
    assert baton_response.status_code == 404


async def test_production_mode_requires_bearer_token(
    api_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "api_key", "secret-token")

    health_response = await api_client.get("/health")
    unauthorized = await api_client.post("/missions", json={"title": "Blocked"})
    authorized = await api_client.post(
        "/missions",
        json={"title": "Allowed"},
        headers={"Authorization": "Bearer secret-token"},
    )

    assert health_response.status_code == 200
    assert health_response.json()["auth_required"] is True
    assert unauthorized.status_code == 401
    assert authorized.status_code == 200


async def test_production_mode_supports_scoped_api_keys(
    api_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "api_key", "")
    monkeypatch.setattr(
        settings, "api_keys", "read-token:reader,op-token:operator,admin-token:admin"
    )

    reader_metrics = await api_client.get(
        "/metrics",
        headers={"Authorization": "Bearer read-token"},
    )
    reader_write = await api_client.post(
        "/missions",
        json={"title": "Blocked"},
        headers={"Authorization": "Bearer read-token"},
    )
    operator_write = await api_client.post(
        "/missions",
        json={"title": "Allowed"},
        headers={"Authorization": "Bearer op-token"},
    )

    assert reader_metrics.status_code == 200
    assert "baton_http_requests_total" in reader_metrics.text
    assert reader_write.status_code == 403
    assert operator_write.status_code == 200


async def test_readiness_reports_auth_configuration(
    api_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "api_key", "")
    monkeypatch.setattr(settings, "api_keys", "")

    not_ready = await api_client.get("/ready")
    monkeypatch.setattr(settings, "api_keys", "admin-token:admin")
    ready = await api_client.get("/ready")

    assert not_ready.status_code == 503
    assert not_ready.json()["auth"] is False
    assert ready.status_code == 200
    assert ready.json()["ok"] is True


async def test_production_init_rejects_unmigrated_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import baton_substrate.db.engine as db_engine

    test_engine = create_async_engine("sqlite+aiosqlite://")
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(db_engine, "engine", test_engine)

    try:
        with pytest.raises(RuntimeError, match="alembic upgrade head"):
            await db_engine.init_db()

        async with test_engine.begin() as conn:
            table_names = await conn.run_sync(
                lambda sync_conn: inspect(sync_conn).get_table_names()
            )
        assert "missions" not in table_names
    finally:
        await test_engine.dispose()


async def test_production_init_accepts_current_migration_without_create_all(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import baton_substrate.db.engine as db_engine

    test_engine = create_async_engine("sqlite+aiosqlite://")
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(db_engine, "engine", test_engine)

    try:
        async with test_engine.begin() as conn:
            await conn.exec_driver_sql("CREATE TABLE alembic_version (version_num VARCHAR(32))")
            await conn.exec_driver_sql(
                "INSERT INTO alembic_version (version_num) VALUES ('0001_initial_schema')"
            )

        await db_engine.init_db()

        async with test_engine.begin() as conn:
            table_names = await conn.run_sync(
                lambda sync_conn: inspect(sync_conn).get_table_names()
            )
        assert table_names == ["alembic_version"]
    finally:
        await test_engine.dispose()


async def test_api_responses_include_security_headers(api_client: AsyncClient) -> None:
    response = await api_client.get("/health")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["x-frame-options"] == "DENY"


async def test_trace_context_headers_and_span_metrics(api_client: AsyncClient) -> None:
    trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
    parent_span_id = "00f067aa0ba902b7"

    response = await api_client.get(
        "/health",
        headers={"traceparent": f"00-{trace_id}-{parent_span_id}-01"},
    )

    assert response.headers["x-trace-id"] == trace_id
    traceparent = response.headers["traceparent"]
    assert re.fullmatch(rf"00-{trace_id}-[0-9a-f]{{16}}-01", traceparent)
    assert traceparent.split("-")[2] != parent_span_id

    mission_id = await _create_mission(api_client, energy_budget=10)
    await api_client.post(
        f"/missions/{mission_id}/agents",
        json={"actor_id": "atlas", "display_name": "Atlas"},
    )
    await api_client.get(f"/missions/{mission_id}/agents")

    metrics = await api_client.get("/metrics")
    assert metrics.status_code == 200
    assert 'baton_spans_total{name="http.request",kind="server",status="ok"}' in metrics.text
    assert 'baton_spans_total{name="event.emit",kind="producer",status="ok"}' in metrics.text
    assert (
        'baton_spans_total{name="service.agent.list_agents",kind="service",status="ok"}'
        in metrics.text
    )


async def test_db_session_span_is_recorded(monkeypatch: pytest.MonkeyPatch) -> None:
    import baton_substrate.db.engine as db_engine

    engine = create_async_engine("sqlite+aiosqlite://")
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(db_engine, "async_session_factory", factory)

    try:
        async with db_engine.get_db() as db:
            await db.execute(text("SELECT 1"))
    finally:
        await engine.dispose()

    from baton_substrate.api.observability import runtime_metrics

    assert (
        'baton_spans_total{name="db.session",kind="client",status="ok"}'
        in runtime_metrics.render_prometheus()
    )


async def test_invalid_numeric_values_are_rejected(api_client: AsyncClient) -> None:
    bad_mission = await api_client.post("/missions", json={"title": "Bad", "energy_budget": -1})
    assert bad_mission.status_code == 422

    mission_id = await _create_mission(api_client)
    bad_lease = await api_client.post(
        f"/missions/{mission_id}/baton/claim",
        json={"actor_id": "atlas", "lease_ms": 0},
    )
    bad_spend = await api_client.post(
        f"/missions/{mission_id}/energy/spend",
        json={"actor_id": "atlas", "amount": -1},
    )

    assert bad_lease.status_code == 422
    assert bad_spend.status_code == 422


async def test_list_agents_includes_allocated_energy(api_client: AsyncClient) -> None:
    mission_id = await _create_mission(api_client)
    await api_client.post(
        f"/missions/{mission_id}/agents",
        json={"actor_id": "atlas", "display_name": "Atlas", "role": "researcher"},
    )

    response = await api_client.get(f"/missions/{mission_id}/agents")

    assert response.status_code == 200
    assert response.json()[0]["energy_balance"] == 5


async def test_high_cardinality_read_routes_are_bounded_and_cursor_addressable(
    api_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import baton_substrate.db.engine as db_engine
    from baton_substrate.services import causal_service

    monkeypatch.setattr(settings, "collection_page_limit_max", 2)
    monkeypatch.setattr(settings, "entity_version_page_limit_max", 2)
    monkeypatch.setattr(settings, "event_page_limit_max", 2)
    mission_id = await _create_mission(api_client, energy_budget=90)

    for index in range(3):
        response = await api_client.post(
            f"/missions/{mission_id}/agents",
            json={
                "actor_id": f"agent-{index}",
                "display_name": f"Agent {index}",
                "role": "researcher",
            },
        )
        assert response.status_code == 200

    agents_page = await api_client.get(f"/missions/{mission_id}/agents?limit=99")
    assert agents_page.status_code == 200
    assert [agent["actor_id"] for agent in agents_page.json()] == ["agent-0", "agent-1"]
    assert agents_page.headers["x-next-cursor"] == "agent-1"

    agents_next = await api_client.get(
        f"/missions/{mission_id}/agents?after={agents_page.headers['x-next-cursor']}&limit=99"
    )
    assert [agent["actor_id"] for agent in agents_next.json()] == ["agent-2"]

    async with db_engine.get_db() as db:
        await world_service.register_entity_type(db, mission_id, "Evidence")
        for entity_index in range(3):
            for version_index in range(3):
                await world_service.upsert_entity(
                    db,
                    mission_id,
                    f"entity-{entity_index}",
                    "Evidence",
                    {"claim": f"v{version_index}"},
                    "agent-0",
                )
        await causal_service.add_edge(db, mission_id, "agent-0", "node-0", "node-1", "supports")
        await causal_service.add_edge(db, mission_id, "agent-0", "node-1", "node-2", "supports")
        await causal_service.add_edge(db, mission_id, "agent-0", "node-2", "node-3", "supports")

    world_page = await api_client.get(f"/missions/{mission_id}/world?limit=99&version_limit=99")
    assert world_page.status_code == 200
    world_body = world_page.json()
    assert [entity["entity_id"] for entity in world_body["entities"]] == [
        "entity-0",
        "entity-1",
    ]
    assert world_page.headers["x-next-cursor"] == "entity-1"
    assert [version["version"] for version in world_body["entities"][0]["versions"]] == [2, 3]

    world_next = await api_client.get(
        f"/missions/{mission_id}/world?after={world_page.headers['x-next-cursor']}&limit=99"
    )
    assert [entity["entity_id"] for entity in world_next.json()["entities"]] == ["entity-2"]

    graph_page = await api_client.get(
        f"/missions/{mission_id}/causal/graph?node_limit=99&edge_limit=99"
    )
    assert graph_page.status_code == 200
    graph_body = graph_page.json()
    assert len(graph_body["nodes"]) == 2
    assert len(graph_body["edges"]) == 2
    assert graph_page.headers["x-next-node-cursor"] == graph_body["nodes"][-1]["node_id"]
    assert graph_page.headers["x-next-edge-cursor"] == graph_body["edges"][-1]["edge_id"]

    for _index in range(3):
        response = await api_client.post(
            f"/missions/{mission_id}/patches/propose",
            json={"actor_id": "agent-0", "patch": {"ops": []}},
        )
        assert response.status_code == 200

    patches_page = await api_client.get(f"/missions/{mission_id}/patches?limit=99&status=pending")
    assert patches_page.status_code == 200
    assert len(patches_page.json()) == 2
    assert patches_page.headers["x-next-cursor"] == patches_page.json()[-1]["proposal_id"]

    patches_next = await api_client.get(
        f"/missions/{mission_id}/patches"
        f"?after={patches_page.headers['x-next-cursor']}&limit=99&status=pending"
    )
    assert len(patches_next.json()) == 1

    events_page = await api_client.get(f"/missions/{mission_id}/events?limit=99")
    assert events_page.status_code == 200
    assert len(events_page.json()["events"]) == 2
    assert events_page.json()["cursor"]


async def test_commit_without_baton_is_forbidden(api_client: AsyncClient) -> None:
    mission_id = await _create_mission(api_client)

    response = await api_client.post(
        f"/missions/{mission_id}/patches/commit",
        json={"actor_id": "atlas", "proposal_id": "prop_missing"},
    )

    assert response.status_code == 403


async def test_energy_overspend_blocks_commit_and_keeps_patch_pending(
    api_client: AsyncClient,
) -> None:
    mission_id = await _create_mission(api_client)
    await _register_evidence_type(mission_id)
    await api_client.post(
        f"/missions/{mission_id}/agents",
        json={"actor_id": "atlas", "display_name": "Atlas", "role": "researcher"},
    )
    await api_client.post(f"/missions/{mission_id}/baton/claim", json={"actor_id": "atlas"})
    proposal = await api_client.post(
        f"/missions/{mission_id}/patches/propose",
        json={
            "actor_id": "atlas",
            "patch": {
                "ops": [
                    {
                        "op": "upsert",
                        "type": "Evidence",
                        "id": "ev-overspend",
                        "value": {"claim": "Energy must gate commits"},
                    }
                ]
            },
        },
    )
    proposal_id = proposal.json()["proposal_id"]

    response = await api_client.post(
        f"/missions/{mission_id}/patches/commit",
        json={"actor_id": "atlas", "proposal_id": proposal_id},
    )

    assert response.status_code == 409
    import baton_substrate.db.engine as db_engine

    async with db_engine.get_db() as db:
        result = await db.execute(select(PatchRow).where(PatchRow.proposal_id == proposal_id))
        assert result.scalar_one().status == "pending"


async def test_export_payload_shape_and_import_validation(api_client: AsyncClient) -> None:
    mission_id = await _create_mission(api_client)
    response = await api_client.post(f"/missions/{mission_id}/export")
    assert response.status_code == 200

    with zipfile.ZipFile(io.BytesIO(response.content), "r") as archive:
        pack = json.loads(archive.read("mission_pack.json"))

    assert pack["schema_version"] == 1
    schema = json.loads(
        resources.files("baton_substrate.contracts")
        .joinpath("mission_pack.schema.json")
        .read_text()
    )
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(pack)
    assert "payload" not in pack["events"][0]["payload"]

    duplicate = await api_client.post(
        "/missions/import",
        files={"file": ("pack.zip", response.content, "application/zip")},
    )
    malformed = await api_client.post(
        "/missions/import",
        files={"file": ("pack.zip", b"not-a-zip", "application/zip")},
    )

    assert duplicate.status_code == 409
    assert malformed.status_code == 400


async def test_import_rejects_malformed_nested_pack(api_client: AsyncClient) -> None:
    pack = _minimal_pack("mis_nested_bad")
    pack["entity_types"] = [{"json_schema": {}, "invariants": []}]
    payload = _mission_pack_zip(pack)

    response = await api_client.post(
        "/missions/import",
        files={"file": ("pack.zip", payload, "application/zip")},
    )

    assert response.status_code == 400
    assert "entity_types[0].type_name" in response.json()["detail"]


async def test_import_rejects_large_uncompressed_member(
    db: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "max_mission_pack_bytes", 256)
    pack = _minimal_pack("mis_zip_bomb")
    mission = pack["mission"]
    assert isinstance(mission, dict)
    pack["mission"] = {**mission, "goal": "x" * 10_000}
    payload = _mission_pack_zip(pack)

    with pytest.raises(export_service.MissionPackError, match="exceeds upload size"):
        await export_service.import_mission_pack(db, payload)


async def test_import_rejects_unknown_or_invalid_event_payloads(api_client: AsyncClient) -> None:
    now = datetime.now(timezone.utc).isoformat()
    actor = {"actor_id": "system", "actor_type": "system", "display_name": "System"}
    unknown = _minimal_pack("mis_unknown_event")
    unknown["events"] = [{"ts": now, "type": "mission.unregistered", "actor": actor, "payload": {}}]
    invalid = _minimal_pack("mis_invalid_event")
    invalid["events"] = [
        {
            "ts": now,
            "type": EventTypes.MISSION_CREATED,
            "actor": actor,
            "payload": {"goal": "", "energy_budget": 10},
        }
    ]

    unknown_response = await api_client.post(
        "/missions/import",
        files={"file": ("pack.zip", _mission_pack_zip(unknown), "application/zip")},
    )
    invalid_response = await api_client.post(
        "/missions/import",
        files={"file": ("pack.zip", _mission_pack_zip(invalid), "application/zip")},
    )

    assert unknown_response.status_code == 400
    assert "Unknown event type" in unknown_response.json()["detail"]
    assert invalid_response.status_code == 400
    assert "Invalid payload" in invalid_response.json()["detail"]


async def test_import_rejects_deterministic_fuzzed_pack_boundaries(
    db: AsyncSession,
) -> None:
    def zip_member(name: str, payload: bytes) -> bytes:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(name, payload)
        return buffer.getvalue()

    fuzzed_payloads = [
        zip_member("wrong.json", b"{}"),
        _mission_pack_zip([]),  # type: ignore[arg-type]
        _mission_pack_zip({"schema_version": "1", "mission": {}}),  # type: ignore[arg-type]
        _mission_pack_zip({"schema_version": 99, "mission": {}}),  # type: ignore[arg-type]
        _mission_pack_zip({"schema_version": 1, "mission": []}),  # type: ignore[arg-type]
        _mission_pack_zip({**_minimal_pack("mis_fuzz_events"), "events": {}}),
        _mission_pack_zip({**_minimal_pack("mis_fuzz_energy"), "energy_accounts": [{}]}),
    ]

    for payload in fuzzed_payloads:
        with pytest.raises(export_service.MissionPackError):
            await export_service.import_mission_pack(db, payload)


async def test_export_import_round_trip_preserves_rich_mission_state(
    api_client: AsyncClient,
    db: AsyncSession,
) -> None:
    mission_id = await _create_mission(api_client, energy_budget=200)
    await _register_evidence_type(mission_id)
    await api_client.post(
        f"/missions/{mission_id}/agents",
        json={"actor_id": "atlas", "display_name": "Atlas", "role": "researcher"},
    )
    await api_client.post(f"/missions/{mission_id}/baton/claim", json={"actor_id": "atlas"})
    accepted = await api_client.post(
        f"/missions/{mission_id}/patches/propose",
        json={
            "actor_id": "atlas",
            "patch": {
                "ops": [
                    {
                        "op": "upsert",
                        "type": "Evidence",
                        "id": "ev-rich",
                        "value": {"claim": "Export/import must preserve rich state"},
                    }
                ]
            },
        },
    )
    await api_client.post(
        f"/missions/{mission_id}/patches/commit",
        json={"actor_id": "atlas", "proposal_id": accepted.json()["proposal_id"]},
    )
    await api_client.post(
        f"/missions/{mission_id}/causal/edge",
        json={
            "actor_id": "atlas",
            "from_id": "ev-rich",
            "to_id": "ev-downstream",
            "type": "depends_on",
            "metadata": {"confidence": "high"},
        },
    )
    rejected = await api_client.post(
        f"/missions/{mission_id}/patches/propose",
        json={
            "actor_id": "atlas",
            "patch": {
                "ops": [
                    {
                        "op": "upsert",
                        "type": "MissingType",
                        "id": "ev-rejected",
                        "value": {"claim": "This must be rejected"},
                    }
                ]
            },
        },
    )
    delete_proposal = await api_client.post(
        f"/missions/{mission_id}/patches/propose",
        json={
            "actor_id": "atlas",
            "patch": {"ops": [{"op": "delete", "type": "Evidence", "id": "ev-rich"}]},
        },
    )
    await api_client.post(
        f"/missions/{mission_id}/patches/commit",
        json={"actor_id": "atlas", "proposal_id": delete_proposal.json()["proposal_id"]},
    )

    import baton_substrate.db.engine as db_engine

    actor = Actor(actor_id="system", actor_type="system", display_name="System")
    async with db_engine.get_db() as write_db:
        for index in range(120):
            await event_service.emit(
                write_db,
                mission_id,
                EventTypes.MISSION_STATUS_CHANGED,
                actor,
                {"status": "running" if index % 2 == 0 else "paused"},
            )

    response = await api_client.post(f"/missions/{mission_id}/export")
    assert response.status_code == 200

    with zipfile.ZipFile(io.BytesIO(response.content), "r") as archive:
        pack = json.loads(archive.read("mission_pack.json"))

    assert len(pack["events"]) >= 130
    assert any(entity["deleted_at"] for entity in pack["entities"])
    assert pack["causal_edges"]
    assert pack["energy_accounts"]
    assert any(patch["proposal_id"] == rejected.json()["proposal_id"] for patch in pack["patches"])

    imported_mission_id = await export_service.import_mission_pack(db, _mission_pack_zip(pack))
    assert imported_mission_id == mission_id

    deleted = (
        await db.execute(
            select(EntityRow).where(
                EntityRow.mission_id == mission_id,
                EntityRow.entity_id == "ev-rich",
            )
        )
    ).scalar_one()
    events = (
        (await db.execute(select(EventRow).where(EventRow.mission_id == mission_id)))
        .scalars()
        .all()
    )
    accounts = (
        (
            await db.execute(
                select(EnergyAccountRow).where(EnergyAccountRow.mission_id == mission_id)
            )
        )
        .scalars()
        .all()
    )
    rejected_patch = (
        await db.execute(
            select(PatchRow).where(PatchRow.proposal_id == rejected.json()["proposal_id"])
        )
    ).scalar_one()

    assert deleted.deleted_by == "atlas"
    assert len(events) == len(pack["events"])
    assert accounts[0].balance < 200
    assert rejected_patch.status == "rejected"


async def test_event_cursor_handles_same_timestamp_ordering(db: AsyncSession) -> None:
    mission_id = "mis_cursor"
    now = datetime.now(timezone.utc).isoformat()
    db.add(
        MissionRow(
            mission_id=mission_id,
            created_at=now,
            title="Cursor",
            goal="",
            energy_budget=100,
            status="idle",
        )
    )
    actor = Actor(actor_id="system", actor_type="system", display_name="System")
    for event_id in ("evt_a", "evt_b", "evt_c"):
        db.add(
            EventRow(
                event_id=event_id,
                mission_id=mission_id,
                ts=now,
                type="mission.test",
                actor_json=actor.model_dump_json(),
                payload_json=json.dumps({"event_id": event_id}),
            )
        )
    await db.flush()

    first_page, cursor = await event_service.query(db, mission_id, limit=2)
    assert [event.event_id for event in first_page] == ["evt_a", "evt_b"]
    assert cursor is not None

    second_page, next_cursor = await event_service.query(db, mission_id, after=cursor, limit=2)
    assert [event.event_id for event in second_page] == ["evt_c"]
    assert next_cursor is None


async def test_concurrent_baton_claims_are_serialized(api_client: AsyncClient) -> None:
    mission_id = await _create_mission(api_client, energy_budget=100)
    actor_ids = [f"agent-{index}" for index in range(8)]

    responses = await asyncio.gather(
        *[
            api_client.post(
                f"/missions/{mission_id}/baton/claim",
                json={"actor_id": actor_id},
            )
            for actor_id in actor_ids
        ]
    )

    assert all(response.status_code == 200 for response in responses)
    state = (await api_client.get(f"/missions/{mission_id}/baton")).json()
    holders_and_queue = [state["holder"], *state["queue"]]
    assert set(holders_and_queue) == set(actor_ids)
    assert len(holders_and_queue) == len(actor_ids)

    import baton_substrate.db.engine as db_engine

    async with db_engine.get_db() as db:
        events = (
            (
                await db.execute(
                    select(EventRow).where(
                        EventRow.mission_id == mission_id,
                        EventRow.type.in_(["baton.claimed", "baton.queued"]),
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(events) == len(actor_ids)


async def test_expired_baton_lease_promotes_queue_under_http_lock(
    api_client: AsyncClient,
) -> None:
    mission_id = await _create_mission(api_client, energy_budget=100)
    await api_client.post(
        f"/missions/{mission_id}/baton/claim",
        json={"actor_id": "atlas", "lease_ms": 1},
    )
    await api_client.post(f"/missions/{mission_id}/baton/claim", json={"actor_id": "sentinel"})
    await asyncio.sleep(0.01)

    response = await api_client.post(
        f"/missions/{mission_id}/baton/claim",
        json={"actor_id": "meridian"},
    )

    assert response.status_code == 200
    state = response.json()
    assert state["holder"] == "sentinel"
    assert state["queue"] == ["meridian"]


async def test_concurrent_commit_is_idempotent_and_spends_energy_once(
    api_client: AsyncClient,
) -> None:
    mission_id = await _create_mission(api_client, energy_budget=100)
    await _register_evidence_type(mission_id)
    await api_client.post(
        f"/missions/{mission_id}/agents",
        json={"actor_id": "atlas", "display_name": "Atlas", "role": "researcher"},
    )
    await api_client.post(f"/missions/{mission_id}/baton/claim", json={"actor_id": "atlas"})
    proposal = await api_client.post(
        f"/missions/{mission_id}/patches/propose",
        json={
            "actor_id": "atlas",
            "patch": {
                "ops": [
                    {
                        "op": "upsert",
                        "type": "Evidence",
                        "id": "ev-race",
                        "value": {"claim": "Concurrent commits must collapse to one write"},
                    }
                ]
            },
        },
    )
    proposal_id = proposal.json()["proposal_id"]

    responses = await asyncio.gather(
        *[
            api_client.post(
                f"/missions/{mission_id}/patches/commit",
                json={"actor_id": "atlas", "proposal_id": proposal_id},
            )
            for _ in range(2)
        ]
    )

    assert [response.status_code for response in responses] == [200, 200]
    committed_flags = [response.json()["committed"] for response in responses]
    assert committed_flags.count(True) == 1
    assert committed_flags.count(False) == 1

    import baton_substrate.db.engine as db_engine

    async with db_engine.get_db() as db:
        patch = (
            await db.execute(select(PatchRow).where(PatchRow.proposal_id == proposal_id))
        ).scalar_one()
        committed_events = (
            (
                await db.execute(
                    select(EventRow).where(
                        EventRow.mission_id == mission_id,
                        EventRow.type == "patch.committed",
                    )
                )
            )
            .scalars()
            .all()
        )
        account = (
            await db.execute(
                select(EnergyAccountRow).where(
                    EnergyAccountRow.mission_id == mission_id,
                    EnergyAccountRow.actor_id == "atlas",
                )
            )
        ).scalar_one()

    assert patch.status == "committed"
    assert len(committed_events) == 1
    assert account.balance == 90


async def test_concurrent_energy_spend_cannot_go_negative(api_client: AsyncClient) -> None:
    mission_id = await _create_mission(api_client, energy_budget=20)
    await api_client.post(
        f"/missions/{mission_id}/agents",
        json={"actor_id": "atlas", "display_name": "Atlas", "role": "researcher"},
    )

    responses = await asyncio.gather(
        *[
            api_client.post(
                f"/missions/{mission_id}/energy/spend",
                json={"actor_id": "atlas", "amount": 15, "reason": "race"},
            )
            for _ in range(2)
        ]
    )

    status_codes = sorted(response.status_code for response in responses)
    assert status_codes == [200, 409]
    balance = (await api_client.get(f"/missions/{mission_id}/energy/atlas")).json()
    assert balance["balance"] == 5


def test_websocket_subprotocol_token_parser() -> None:
    encoded = base64.urlsafe_b64encode(b"secret-token").decode("ascii").rstrip("=")

    assert _token_from_subprotocol(f"baton.auth, baton.token.{encoded}") == "secret-token"
    assert _token_from_subprotocol("baton.auth, baton.token.not-valid-***") is None
