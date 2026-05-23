from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
import json
from pathlib import Path
from typing import Any

from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from baton_substrate.api.main import create_app
from baton_substrate.db.schema import Base
import baton_substrate.demo.simulator as demo_simulator
import baton_substrate.db.engine as db_engine


@asynccontextmanager
async def _example_client() -> AsyncGenerator[AsyncClient, None]:
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)

    @asynccontextmanager
    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def noop_init_db() -> None:
        pass

    original_get_db = db_engine.get_db
    original_init_db = db_engine.init_db
    original_demo_get_db = getattr(demo_simulator, "get_db")
    original_demo_init_db = getattr(demo_simulator, "init_db")
    db_engine.get_db = override_get_db
    db_engine.init_db = noop_init_db
    setattr(demo_simulator, "get_db", override_get_db)
    setattr(demo_simulator, "init_db", noop_init_db)

    app = create_app()
    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(transport=transport, base_url="http://example.test") as client:
            yield client
    finally:
        db_engine.get_db = original_get_db
        db_engine.init_db = original_init_db
        setattr(demo_simulator, "get_db", original_demo_get_db)
        setattr(demo_simulator, "init_db", original_demo_init_db)
        await engine.dispose()


def _json_or_summary(response: Response) -> Any:
    content_type = response.headers.get("content-type", "")
    if "application/json" in content_type:
        return response.json()
    return {
        "content_type": content_type,
        "bytes": len(response.content),
    }


def _record(method: str, path: str, response: Response) -> dict[str, Any]:
    example = {
        "method": method,
        "path": path,
        "status_code": response.status_code,
        "response": _json_or_summary(response),
    }
    pagination_headers = {
        key: response.headers[key]
        for key in ("x-next-cursor", "x-next-node-cursor", "x-next-edge-cursor")
        if key in response.headers
    }
    if pagination_headers:
        example["pagination_headers"] = pagination_headers
    return example


async def run_api_examples(out_path: Path) -> dict[str, Any]:
    examples: list[dict[str, Any]] = []
    async with _example_client() as client:
        response = await client.get("/health")
        response.raise_for_status()
        examples.append(_record("GET", "/health", response))

        response = await client.post("/demo/start")
        response.raise_for_status()
        mission_id = str(response.json()["mission_id"])
        examples.append(_record("POST", "/demo/start", response))

        paths = [
            f"/missions/{mission_id}",
            f"/missions/{mission_id}/agents",
            f"/missions/{mission_id}/world",
            f"/missions/{mission_id}/patches?limit=3",
            f"/missions/{mission_id}/causal/graph",
            f"/missions/{mission_id}/events?limit=3",
        ]
        for path in paths:
            response = await client.get(path)
            response.raise_for_status()
            examples.append(_record("GET", path, response))

        response = await client.post(f"/missions/{mission_id}/export")
        response.raise_for_status()
        examples.append(_record("POST", f"/missions/{mission_id}/export", response))

    report = {
        "schema_version": 1,
        "ok": True,
        "mission_id": mission_id,
        "examples": examples,
        "claim_boundary": "In-process API examples executed against an isolated SQLite app.",
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report
