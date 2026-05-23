from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from baton_substrate.db.schema import (
    AgentRow,
    Base,
    BatonStateRow,
    CausalEdgeRow,
    CausalNodeRow,
    EnergyAccountRow,
    EntityRow,
    EntityTypeRow,
    EntityVersionRow,
    EventRow,
    MissionRow,
    PatchRow,
)
from baton_substrate.models.common import Patch, PatchOp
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


@dataclass(frozen=True)
class MissionCounts:
    missions: int
    entity_types: int
    entities: int
    entity_versions: int
    patches: int
    causal_nodes: int
    causal_edges: int
    energy_accounts: int
    baton_states: int
    agents: int
    events: int


async def _sqlite_factory(db_path: Path) -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return engine, async_sessionmaker(engine, expire_on_commit=False)


async def _build_sample_mission(factory: async_sessionmaker[AsyncSession]) -> str:
    async with factory() as db:
        mission = await mission_service.create_mission(
            db,
            title="Backup Restore Drill",
            goal="Prove SQLite and mission pack restore paths preserve operational state.",
            energy_budget=240,
        )
        mission_id = mission.mission_id
        await world_service.register_entity_type(
            db,
            mission_id,
            "Evidence",
            json_schema={
                "type": "object",
                "properties": {"claim": {"type": "string"}, "confidence": {"type": "string"}},
                "required": ["claim"],
            },
            invariants=[{"rule": "required_fields", "fields": ["claim"], "severity": "hard"}],
        )
        await agent_service.register(db, mission_id, "atlas", "Atlas", "implementer")
        await energy_service.auto_allocate(db, mission_id, "atlas")
        await agent_service.register(db, mission_id, "sentinel", "Sentinel", "critic")
        await energy_service.auto_allocate(db, mission_id, "sentinel")
        await baton_service.claim(db, mission_id, "atlas")
        proposal = await patch_service.propose(
            db,
            mission_id,
            "atlas",
            Patch(
                ops=[
                    PatchOp(
                        op="upsert",
                        type="Evidence",
                        id="ev-backup-contract",
                        value={
                            "claim": "Backups must preserve mission state and replay evidence.",
                            "confidence": "high",
                        },
                    )
                ]
            ),
        )
        await patch_service.commit(db, mission_id, "atlas", proposal.proposal_id)
        await causal_service.add_edge(
            db,
            mission_id,
            "atlas",
            "ev-backup-contract",
            "restore-review",
            "depends_on",
            {"drill": "backup_restore"},
        )
        await causal_service.invalidate_downstream(db, mission_id, "ev-backup-contract", "sentinel")
        await mission_service.update_status(db, mission_id, "paused")
        await db.commit()
        return mission_id


async def _export_pack(factory: async_sessionmaker[AsyncSession], mission_id: str) -> bytes:
    async with factory() as db:
        return await export_service.export_mission_pack(db, mission_id)


async def _import_pack(
    factory: async_sessionmaker[AsyncSession],
    pack_bytes: bytes,
) -> str:
    async with factory() as db:
        mission_id = await export_service.import_mission_pack(db, pack_bytes)
        await db.commit()
        return mission_id


async def _count(
    db: AsyncSession,
    row: type[Any],
    mission_id: str,
) -> int:
    result = await db.execute(
        select(func.count()).select_from(row).where(row.mission_id == mission_id)
    )
    value = result.scalar_one()
    if not isinstance(value, int):
        raise RuntimeError(f"Unexpected count type for {row.__tablename__}")
    return value


async def _counts(factory: async_sessionmaker[AsyncSession], mission_id: str) -> MissionCounts:
    async with factory() as db:
        mission_result = await db.execute(
            select(func.count()).select_from(MissionRow).where(MissionRow.mission_id == mission_id)
        )
        missions = mission_result.scalar_one()
        if not isinstance(missions, int):
            raise RuntimeError("Unexpected count type for missions")
        return MissionCounts(
            missions=missions,
            entity_types=await _count(db, EntityTypeRow, mission_id),
            entities=await _count(db, EntityRow, mission_id),
            entity_versions=await _count(db, EntityVersionRow, mission_id),
            patches=await _count(db, PatchRow, mission_id),
            causal_nodes=await _count(db, CausalNodeRow, mission_id),
            causal_edges=await _count(db, CausalEdgeRow, mission_id),
            energy_accounts=await _count(db, EnergyAccountRow, mission_id),
            baton_states=await _count(db, BatonStateRow, mission_id),
            agents=await _count(db, AgentRow, mission_id),
            events=await _count(db, EventRow, mission_id),
        )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _pack_counts(pack_bytes: bytes) -> dict[str, int]:
    import io
    import zipfile

    with zipfile.ZipFile(io.BytesIO(pack_bytes), "r") as archive:
        pack = json.loads(archive.read("mission_pack.json"))
    return {
        "entity_types": len(pack.get("entity_types", [])),
        "entities": len(pack.get("entities", [])),
        "entity_versions": len(pack.get("entity_versions", [])),
        "patches": len(pack.get("patches", [])),
        "causal_nodes": len(pack.get("causal_nodes", [])),
        "causal_edges": len(pack.get("causal_edges", [])),
        "energy_accounts": len(pack.get("energy_accounts", [])),
        "agents": len(pack.get("agents", [])),
        "events": len(pack.get("events", [])),
    }


async def run_backup_restore_drill(work_dir: Path) -> dict[str, Any]:
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True)

    source_db = work_dir / "source.sqlite"
    sqlite_backup = work_dir / "backup.sqlite"
    restored_from_backup_db = work_dir / "restored-from-sqlite.sqlite"
    restored_from_pack_db = work_dir / "restored-from-pack.sqlite"
    mission_pack_path = work_dir / "mission_pack.zip"
    report_path = work_dir / "backup-restore-report.json"

    source_engine, source_factory = await _sqlite_factory(source_db)
    try:
        mission_id = await _build_sample_mission(source_factory)
        source_counts = await _counts(source_factory, mission_id)
        pack_bytes = await _export_pack(source_factory, mission_id)
    finally:
        await source_engine.dispose()

    mission_pack_path.write_bytes(pack_bytes)
    shutil.copy2(source_db, sqlite_backup)

    backup_engine, backup_factory = await _sqlite_factory(restored_from_backup_db)
    await backup_engine.dispose()
    shutil.copy2(sqlite_backup, restored_from_backup_db)
    backup_engine, backup_factory = await _sqlite_factory(restored_from_backup_db)
    try:
        backup_counts = await _counts(backup_factory, mission_id)
    finally:
        await backup_engine.dispose()

    pack_engine, pack_factory = await _sqlite_factory(restored_from_pack_db)
    try:
        restored_mission_id = await _import_pack(pack_factory, pack_bytes)
        pack_restore_counts = await _counts(pack_factory, restored_mission_id)
    finally:
        await pack_engine.dispose()

    if backup_counts != source_counts:
        raise RuntimeError("SQLite backup restore counts diverged from source")
    if pack_restore_counts != source_counts:
        raise RuntimeError("Mission pack restore counts diverged from source")

    report = {
        "schema_version": 1,
        "ok": True,
        "mission_id": mission_id,
        "paths": {
            "source_db": str(source_db),
            "sqlite_backup": str(sqlite_backup),
            "restored_from_sqlite_db": str(restored_from_backup_db),
            "mission_pack": str(mission_pack_path),
            "restored_from_pack_db": str(restored_from_pack_db),
        },
        "artifacts": {
            "source_db_sha256": _sha256(source_db),
            "sqlite_backup_sha256": _sha256(sqlite_backup),
            "mission_pack_sha256": _sha256(mission_pack_path),
            "restored_from_sqlite_db_sha256": _sha256(restored_from_backup_db),
            "restored_from_pack_db_sha256": _sha256(restored_from_pack_db),
        },
        "source_counts": asdict(source_counts),
        "sqlite_backup_counts": asdict(backup_counts),
        "mission_pack_restore_counts": asdict(pack_restore_counts),
        "mission_pack_member_counts": _pack_counts(pack_bytes),
        "claim_boundary": (
            "Local SQLite and mission-pack restore drill; not a substitute for managed "
            "database backups or disaster-recovery testing in a deployed environment."
        ),
    }
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report
