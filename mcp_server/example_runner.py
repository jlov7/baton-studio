from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

import main as mcp_main


def _example_response(tool: str, payload: Any) -> Any:
    if tool == "baton.event_taxonomy":
        events = payload.get("events", {}) if isinstance(payload, dict) else {}
        return {
            "schema_version": payload.get("schema_version"),
            "event_count": len(events),
            "sample_events": sorted(events)[:5],
        }
    return payload


async def run_mcp_examples(out_path: Path) -> dict[str, Any]:
    async def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/health":
            return httpx.Response(200, json={"ok": True, "auth_required": False})
        if request.method == "GET" and request.url.path == "/missions/mis_example/world":
            return httpx.Response(
                200,
                json={"mission_id": "mis_example", "types": [], "entities": []},
            )
        if request.method == "GET" and request.url.path == "/missions/mis_example/types":
            return httpx.Response(200, json=[])
        if request.method == "POST" and request.url.path == "/missions/mis_example/baton/claim":
            return httpx.Response(
                200,
                json={"holder": "atlas", "queue": [], "lease_expires_at": "2030-01-01T00:00:00Z"},
            )
        if request.method == "GET" and request.url.path == "/missions/mis_example/energy/atlas":
            return httpx.Response(
                200,
                json={"actor_id": "atlas", "balance": 100, "mission_budget": 100},
            )
        return httpx.Response(404, json={"detail": f"No example handler for {request.url.path}"})

    original_client = mcp_main.client
    stub_client = httpx.AsyncClient(
        base_url="http://example.test",
        transport=httpx.MockTransport(handler),
    )
    mcp_main.client = stub_client
    examples: list[dict[str, Any]] = []
    try:
        calls = [
            ("baton.health", {}),
            ("baton.event_taxonomy", {}),
            ("baton.read_world", {"mission_id": "mis_example"}),
            ("baton.list_types", {"mission_id": "mis_example"}),
            ("baton.claim_baton", {"mission_id": "mis_example", "actor_id": "atlas"}),
            ("baton.energy_balance", {"mission_id": "mis_example", "actor_id": "atlas"}),
        ]
        for tool, arguments in calls:
            result = await mcp_main.call_tool(tool, arguments)
            payload = json.loads(result[0].text)
            if "error" in payload:
                raise RuntimeError(f"{tool} example failed: {payload}")
            examples.append(
                {
                    "tool": tool,
                    "arguments": arguments,
                    "response": _example_response(tool, payload),
                }
            )
    finally:
        mcp_main.client = original_client
        await stub_client.aclose()

    report = {
        "schema_version": 1,
        "ok": True,
        "examples": examples,
        "claim_boundary": "MCP examples execute tool calls against a deterministic backend mock.",
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report
