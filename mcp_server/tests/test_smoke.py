from __future__ import annotations

import json

import httpx
import pytest

import main as mcp_main


@pytest.mark.asyncio
async def test_list_tools_exposes_core_surface() -> None:
    tools = await mcp_main.list_tools()
    tool_names = {tool.name for tool in tools}

    assert "baton.health" in tool_names
    assert "baton.event_taxonomy" in tool_names
    assert "baton.read_world" in tool_names
    assert "baton.commit_patch" in tool_names
    commit_tool = next(tool for tool in tools if tool.name == "baton.commit_patch")
    assert commit_tool.inputSchema["required"] == ["mission_id", "actor_id", "proposal_id"]


@pytest.mark.asyncio
async def test_all_tools_have_strict_object_schemas() -> None:
    tools = await mcp_main.list_tools()

    assert {tool.name for tool in tools} == {
        "baton.health",
        "baton.event_taxonomy",
        "baton.read_world",
        "baton.list_types",
        "baton.propose_patch",
        "baton.claim_baton",
        "baton.release_baton",
        "baton.commit_patch",
        "baton.add_causal_edge",
        "baton.energy_balance",
        "baton.energy_spend",
    }
    for tool in tools:
        assert tool.inputSchema["type"] == "object"
        assert isinstance(tool.inputSchema["properties"], dict)
        assert isinstance(tool.inputSchema["required"], list)


async def _with_stubbed_client(
    monkeypatch: pytest.MonkeyPatch,
    handler,
) -> httpx.AsyncClient:
    stub_client = httpx.AsyncClient(
        base_url="http://example.test",
        transport=httpx.MockTransport(handler),
    )
    monkeypatch.setattr(mcp_main, "client", stub_client)
    return stub_client


@pytest.mark.asyncio
async def test_health_tool_proxies_backend_response(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/health"
        return httpx.Response(200, json={"ok": True})

    original_client = mcp_main.client
    stub_client = await _with_stubbed_client(monkeypatch, handler)

    try:
        payload = await mcp_main.call_tool("baton.health", {})
    finally:
        await stub_client.aclose()
        monkeypatch.setattr(mcp_main, "client", original_client)

    assert json.loads(payload[0].text) == {"ok": True}


@pytest.mark.asyncio
async def test_event_taxonomy_tool_returns_versioned_contract() -> None:
    payload = await mcp_main.call_tool("baton.event_taxonomy", {})
    data = json.loads(payload[0].text)

    assert data["schema_version"] == 1
    assert "mission.created" in data["events"]
    assert data["events"]["mission.created"]["payload_schema"]["required"] == [
        "title",
        "goal",
        "energy_budget",
    ]


@pytest.mark.asyncio
async def test_auth_header_is_forwarded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("BATON_API_KEY", "secret-token")

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer secret-token"
        return httpx.Response(200, json={"ok": True})

    stub_client = await _with_stubbed_client(monkeypatch, handler)
    try:
        payload = await mcp_main.call_tool("baton.health", {})
    finally:
        await stub_client.aclose()

    assert json.loads(payload[0].text) == {"ok": True}


@pytest.mark.asyncio
async def test_backend_non_200_returns_structured_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"detail": "Mission missing"})

    stub_client = await _with_stubbed_client(monkeypatch, handler)
    try:
        payload = await mcp_main.call_tool("baton.read_world", {"mission_id": "missing"})
    finally:
        await stub_client.aclose()

    data = json.loads(payload[0].text)
    assert data["error"] == "World read failed"
    assert data["details"]["status_code"] == 404
    assert data["details"]["response"] == {"detail": "Mission missing"}


@pytest.mark.asyncio
async def test_auth_failure_returns_structured_error(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"detail": "Unauthorized"})

    stub_client = await _with_stubbed_client(monkeypatch, handler)
    try:
        payload = await mcp_main.call_tool("baton.health", {})
    finally:
        await stub_client.aclose()

    data = json.loads(payload[0].text)
    assert data["error"] == "Health check failed"
    assert data["details"]["status_code"] == 401


@pytest.mark.asyncio
async def test_malformed_backend_response_is_wrapped(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(502, text="<html>bad gateway</html>")

    stub_client = await _with_stubbed_client(monkeypatch, handler)
    try:
        payload = await mcp_main.call_tool("baton.read_world", {"mission_id": "mis_1"})
    finally:
        await stub_client.aclose()

    data = json.loads(payload[0].text)
    assert data["error"] == "World read failed"
    assert data["details"]["response"] == {"raw": "<html>bad gateway</html>"}


@pytest.mark.asyncio
async def test_commit_without_baton_returns_specific_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/missions/mis_1/patches/commit"
        return httpx.Response(403, json={"detail": "Actor atlas does not hold the baton"})

    stub_client = await _with_stubbed_client(monkeypatch, handler)
    try:
        payload = await mcp_main.call_tool(
            "baton.commit_patch",
            {"mission_id": "mis_1", "actor_id": "atlas", "proposal_id": "prop_1"},
        )
    finally:
        await stub_client.aclose()

    data = json.loads(payload[0].text)
    assert data["error"] == "Baton not held"
    assert data["details"]["status_code"] == 403


@pytest.mark.asyncio
async def test_connection_failure_has_actionable_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    stub_client = await _with_stubbed_client(monkeypatch, handler)
    try:
        payload = await mcp_main.call_tool("baton.health", {})
    finally:
        await stub_client.aclose()

    data = json.loads(payload[0].text)
    assert data["error"] == "Cannot connect to Baton backend"
    assert "BATON_BACKEND_URL" in data["details"]["hint"]


@pytest.mark.asyncio
async def test_causal_edge_tool_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/missions/mis_1/causal/edge"
        assert json.loads(request.content) == {
            "actor_id": "atlas",
            "from_id": "ev-1",
            "to_id": "ps-1",
            "type": "supports",
            "metadata": {"confidence": 0.8},
        }
        return httpx.Response(200, json={"edge_id": "edg_1"})

    stub_client = await _with_stubbed_client(monkeypatch, handler)
    try:
        payload = await mcp_main.call_tool(
            "baton.add_causal_edge",
            {
                "mission_id": "mis_1",
                "actor_id": "atlas",
                "from_id": "ev-1",
                "to_id": "ps-1",
                "type": "supports",
                "metadata": {"confidence": 0.8},
            },
        )
    finally:
        await stub_client.aclose()

    assert json.loads(payload[0].text) == {"edge_id": "edg_1"}


@pytest.mark.asyncio
async def test_energy_spend_error_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/missions/mis_1/energy/spend"
        assert json.loads(request.content)["amount"] == 50
        return httpx.Response(409, json={"detail": "Insufficient energy"})

    stub_client = await _with_stubbed_client(monkeypatch, handler)
    try:
        payload = await mcp_main.call_tool(
            "baton.energy_spend",
            {"mission_id": "mis_1", "actor_id": "atlas", "amount": 50},
        )
    finally:
        await stub_client.aclose()

    data = json.loads(payload[0].text)
    assert data["error"] == "Energy spend failed"
    assert data["details"]["status_code"] == 409


@pytest.mark.asyncio
async def test_list_types_tool_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/missions/mis_1/types"
        return httpx.Response(200, json=[{"type_name": "Evidence"}])

    stub_client = await _with_stubbed_client(monkeypatch, handler)
    try:
        payload = await mcp_main.call_tool("baton.list_types", {"mission_id": "mis_1"})
    finally:
        await stub_client.aclose()

    assert json.loads(payload[0].text) == [{"type_name": "Evidence"}]


@pytest.mark.asyncio
async def test_propose_patch_tool_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/missions/mis_1/patches/propose"
        assert json.loads(request.content) == {
            "actor_id": "atlas",
            "patch": {"ops": [{"op": "delete", "type": "Evidence", "id": "ev-1"}]},
        }
        return httpx.Response(200, json={"proposal_id": "prop_1", "accepted": True})

    stub_client = await _with_stubbed_client(monkeypatch, handler)
    try:
        payload = await mcp_main.call_tool(
            "baton.propose_patch",
            {
                "mission_id": "mis_1",
                "actor_id": "atlas",
                "patch": {"ops": [{"op": "delete", "type": "Evidence", "id": "ev-1"}]},
            },
        )
    finally:
        await stub_client.aclose()

    assert json.loads(payload[0].text) == {"proposal_id": "prop_1", "accepted": True}


@pytest.mark.asyncio
async def test_claim_and_release_baton_tool_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, str, dict[str, object]]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"holder": "atlas", "queue": []})

    stub_client = await _with_stubbed_client(monkeypatch, handler)
    try:
        claim = await mcp_main.call_tool(
            "baton.claim_baton",
            {"mission_id": "mis_1", "actor_id": "atlas", "lease_ms": 1234},
        )
        release = await mcp_main.call_tool(
            "baton.release_baton",
            {"mission_id": "mis_1", "actor_id": "atlas"},
        )
    finally:
        await stub_client.aclose()

    assert json.loads(claim[0].text) == {"holder": "atlas", "queue": []}
    assert json.loads(release[0].text) == {"holder": "atlas", "queue": []}
    assert calls == [
        (
            "POST",
            "/missions/mis_1/baton/claim",
            {"actor_id": "atlas", "lease_ms": 1234},
        ),
        ("POST", "/missions/mis_1/baton/release", {"actor_id": "atlas"}),
    ]


@pytest.mark.asyncio
async def test_energy_balance_tool_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/missions/mis_1/energy/atlas"
        return httpx.Response(200, json={"actor_id": "atlas", "balance": 40})

    stub_client = await _with_stubbed_client(monkeypatch, handler)
    try:
        payload = await mcp_main.call_tool(
            "baton.energy_balance",
            {"mission_id": "mis_1", "actor_id": "atlas"},
        )
    finally:
        await stub_client.aclose()

    assert json.loads(payload[0].text) == {"actor_id": "atlas", "balance": 40}
