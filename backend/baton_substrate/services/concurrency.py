from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

_locks: dict[str, asyncio.Lock] = {}
_locks_guard = asyncio.Lock()


@asynccontextmanager
async def mission_write_lock(mission_id: str) -> AsyncGenerator[None, None]:
    async with _locks_guard:
        lock = _locks.setdefault(mission_id, asyncio.Lock())

    async with lock:
        yield
