from __future__ import annotations

import io
import json
import zipfile

from sqlalchemy.ext.asyncio import AsyncSession

from baton_substrate.models.common import Patch, PatchOp
from baton_substrate.ops.mission_pack_verifier import verify_mission_pack_bytes
from baton_substrate.services import (
    agent_service,
    baton_service,
    causal_service,
    energy_service,
    export_service,
    mission_service,
    patch_service,
    world_service,
)


def _pack_bytes(pack: dict[str, object]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("mission_pack.json", json.dumps(pack))
    return buffer.getvalue()


async def _demo_pack(db: AsyncSession) -> dict[str, object]:
    mission = await mission_service.create_mission(db, "Replay", "Verify replay", 100)
    await mission_service.update_status(db, mission.mission_id, "running")
    await world_service.register_entity_type(
        db,
        mission.mission_id,
        "Evidence",
        json_schema={
            "type": "object",
            "properties": {"claim": {"type": "string"}},
            "required": ["claim"],
        },
        invariants=[{"rule": "required_fields", "fields": ["claim"], "severity": "hard"}],
    )
    await agent_service.register(db, mission.mission_id, "atlas", "Atlas", "researcher")
    await energy_service.auto_allocate(db, mission.mission_id, "atlas")
    await baton_service.claim(db, mission.mission_id, "atlas")
    proposal = await patch_service.propose(
        db,
        mission.mission_id,
        "atlas",
        Patch(
            ops=[
                PatchOp(
                    op="upsert",
                    type="Evidence",
                    id="ev-001",
                    value={"claim": "Shared state preserves coordination context"},
                ),
                PatchOp(
                    op="upsert",
                    type="Evidence",
                    id="ev-002",
                    value={"claim": "Causal replay detects stale assumptions"},
                ),
            ]
        ),
    )
    assert proposal.accepted is True
    await patch_service.commit(db, mission.mission_id, "atlas", proposal.proposal_id)
    await energy_service.spend(db, mission.mission_id, "atlas", 20, "patch_commit")
    await causal_service.add_edge(db, mission.mission_id, "atlas", "ev-001", "ev-002", "supports")
    await causal_service.invalidate_downstream(db, mission.mission_id, "ev-001", "atlas")
    await baton_service.release(db, mission.mission_id, "atlas")
    await mission_service.update_status(db, mission.mission_id, "exported")
    data = await export_service.export_mission_pack(db, mission.mission_id)

    with zipfile.ZipFile(io.BytesIO(data), "r") as archive:
        pack = json.loads(archive.read("mission_pack.json"))
    assert isinstance(pack, dict)
    return pack


async def test_mission_pack_replay_verifier_accepts_exported_demo(
    db: AsyncSession,
) -> None:
    pack = await _demo_pack(db)
    report = verify_mission_pack_bytes(_pack_bytes(pack))
    second = verify_mission_pack_bytes(_pack_bytes(pack))

    assert report.ok is True
    assert report.failure_count == 0
    assert report.mission_id == pack["mission"]["mission_id"]  # type: ignore[index]
    assert report.event_count == len(pack["events"])  # type: ignore[arg-type]
    assert report.replay_digest == second.replay_digest
    assert "not independent" in report.claim_boundary


async def test_mission_pack_replay_verifier_rejects_event_order_drift(
    db: AsyncSession,
) -> None:
    pack = await _demo_pack(db)
    events = pack["events"]  # type: ignore[index]
    events[0], events[1] = events[1], events[0]  # type: ignore[index]

    report = verify_mission_pack_bytes(_pack_bytes(pack))

    assert report.ok is False
    assert any("events must be sorted" in failure for failure in report.failures)


async def test_mission_pack_replay_verifier_rejects_causal_edge_without_event(
    db: AsyncSession,
) -> None:
    pack = await _demo_pack(db)
    edge = pack["causal_edges"][0]  # type: ignore[index]
    pack["events"] = [  # type: ignore[index]
        event
        for event in pack["events"]  # type: ignore[index]
        if event["payload"].get("edge_id") != edge["edge_id"]
    ]

    report = verify_mission_pack_bytes(_pack_bytes(pack))

    assert report.ok is False
    assert any("missing causal.edge_added event" in failure for failure in report.failures)


async def test_mission_pack_replay_verifier_rejects_energy_replay_mismatch(
    db: AsyncSession,
) -> None:
    pack = await _demo_pack(db)
    account = pack["energy_accounts"][0]  # type: ignore[index]
    account["balance"] += 1

    report = verify_mission_pack_bytes(_pack_bytes(pack))

    assert report.ok is False
    assert any("energy replay" in failure for failure in report.failures)
