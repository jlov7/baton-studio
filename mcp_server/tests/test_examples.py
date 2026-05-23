from __future__ import annotations

import example_runner
import pytest


@pytest.mark.asyncio
async def test_mcp_examples_execute_tool_calls(tmp_path) -> None:
    report = await example_runner.run_mcp_examples(tmp_path / "mcp-examples.json")

    assert report["ok"] is True
    assert [example["tool"] for example in report["examples"]] == [
        "baton.health",
        "baton.event_taxonomy",
        "baton.read_world",
        "baton.list_types",
        "baton.claim_baton",
        "baton.energy_balance",
    ]
    assert report["examples"][1]["response"]["event_count"] > 0
