from __future__ import annotations

from baton_substrate.ops.backup_restore import run_backup_restore_drill


async def test_backup_restore_drill_round_trips_sqlite_and_mission_pack(tmp_path) -> None:
    report = await run_backup_restore_drill(tmp_path / "drill")

    assert report["ok"] is True
    assert report["source_counts"] == report["sqlite_backup_counts"]
    assert report["source_counts"] == report["mission_pack_restore_counts"]
    assert report["source_counts"]["events"] >= 10
    assert "not a substitute for managed database backups" in report["claim_boundary"]
