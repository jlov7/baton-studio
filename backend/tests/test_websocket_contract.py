from __future__ import annotations

import asyncio
import base64
from collections.abc import Iterator
from contextlib import asynccontextmanager
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from starlette.websockets import WebSocketDisconnect

from baton_substrate.api.main import create_app
from baton_substrate.config import settings
from baton_substrate.db.schema import Base
from baton_substrate.ws.manager import ConnectionManager, manager


@pytest.fixture
def ws_client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )

    async def setup_db() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(setup_db())
    factory = async_sessionmaker(engine, expire_on_commit=False)

    @asynccontextmanager
    async def override_get_db() -> Iterator[AsyncSession]:
        async with factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def noop_init_db() -> None:
        pass

    import baton_substrate.db.engine as db_engine

    monkeypatch.setattr(db_engine, "get_db", override_get_db)
    monkeypatch.setattr(db_engine, "init_db", noop_init_db)

    with TestClient(create_app()) as client:
        yield client

    asyncio.run(engine.dispose())


def _create_mission(client: TestClient, headers: dict[str, str] | None = None) -> str:
    response = client.post(
        "/missions",
        json={"title": "WebSocket", "energy_budget": 100},
        headers=headers,
    )
    assert response.status_code == 200
    return str(response.json()["mission_id"])


def _protocol_token(token: str) -> str:
    encoded = base64.urlsafe_b64encode(token.encode("utf-8")).decode("ascii").rstrip("=")
    return f"baton.token.{encoded}"


def test_websocket_receives_events_and_disconnects_cleanly(ws_client: TestClient) -> None:
    mission_id = _create_mission(ws_client)

    with ws_client.websocket_connect(f"/ws/{mission_id}") as ws:
        response = ws_client.post(
            f"/missions/{mission_id}/baton/claim",
            json={"actor_id": "atlas"},
        )
        assert response.status_code == 200
        event = ws.receive_json()
        assert event["type"] == "baton.claimed"
        assert event["payload"]["holder"] == "atlas"

    assert asyncio.run(manager.connection_count(mission_id)) == 0


def test_websocket_rejects_missing_mission(ws_client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect) as exc:
        with ws_client.websocket_connect("/ws/missing"):
            pass

    assert exc.value.code == 1008


def test_websocket_production_auth_uses_subprotocol_tokens(
    ws_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "api_key", "")
    monkeypatch.setattr(settings, "api_keys", "admin-token:admin,reader-token:reader")
    mission_id = _create_mission(ws_client, headers={"Authorization": "Bearer admin-token"})

    with pytest.raises(WebSocketDisconnect) as exc:
        with ws_client.websocket_connect(f"/ws/{mission_id}"):
            pass
    assert exc.value.code == 1008

    with ws_client.websocket_connect(
        f"/ws/{mission_id}",
        subprotocols=["baton.auth", _protocol_token("reader-token")],
    ) as ws:
        assert ws.accepted_subprotocol == "baton.auth"


def test_websocket_replays_events_after_cursor(ws_client: TestClient) -> None:
    mission_id = _create_mission(ws_client)
    agent_response = ws_client.post(
        f"/missions/{mission_id}/agents",
        json={"actor_id": "atlas", "display_name": "Atlas", "role": "researcher"},
    )
    assert agent_response.status_code == 200
    first_page = ws_client.get(f"/missions/{mission_id}/events?limit=1").json()
    assert first_page["cursor"]

    cursor = quote(first_page["cursor"], safe="")

    with ws_client.websocket_connect(f"/ws/{mission_id}?after={cursor}") as ws:
        replayed = ws.receive_json()
        assert replayed["type"] != "mission.created"
        assert replayed["event_id"] != first_page["events"][0]["event_id"]


class _SlowSocket:
    async def accept(self, subprotocol: str | None = None) -> None:
        self.subprotocol = subprotocol

    async def send_json(self, _message: dict[str, object]) -> None:
        await asyncio.sleep(0.05)


@pytest.mark.asyncio
async def test_websocket_broadcast_drops_slow_consumers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "websocket_send_timeout_ms", 1)
    local_manager = ConnectionManager()
    socket = _SlowSocket()
    await local_manager.connect("mis_slow", socket)  # type: ignore[arg-type]

    await local_manager.broadcast("mis_slow", {"type": "mission.created"})

    assert await local_manager.connection_count("mis_slow") == 0
