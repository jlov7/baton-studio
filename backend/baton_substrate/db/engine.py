from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
import logging
from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from baton_substrate.api.observability import async_trace_span
from baton_substrate.config import settings
from baton_substrate.db.schema import Base

logger = logging.getLogger("baton_substrate.db")

engine = create_async_engine(settings.database_url, echo=False)
async_session_factory = async_sessionmaker(engine, expire_on_commit=False)


def _alembic_script() -> ScriptDirectory:
    backend_dir = Path(__file__).resolve().parents[2]
    config = Config(str(backend_dir / "alembic.ini"))
    config.set_main_option("script_location", str(backend_dir / "migrations"))
    return ScriptDirectory.from_config(config)


def _apply_sqlite_compat_migrations(conn: Connection) -> None:
    if conn.dialect.name != "sqlite":
        return
    tables = {
        row[0]
        for row in conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'").all()
    }
    if "entities" not in tables:
        return
    entity_columns = {
        row["name"] for row in conn.exec_driver_sql("PRAGMA table_info(entities)").mappings()
    }
    if "deleted_at" not in entity_columns:
        conn.exec_driver_sql("ALTER TABLE entities ADD COLUMN deleted_at TEXT")
    if "deleted_by" not in entity_columns:
        conn.exec_driver_sql("ALTER TABLE entities ADD COLUMN deleted_by TEXT")


def _assert_migrations_current(conn: Connection) -> None:
    expected_heads = set(_alembic_script().get_heads())
    current_heads = set(MigrationContext.configure(conn).get_current_heads())
    if current_heads != expected_heads:
        raise RuntimeError(
            "Production database is not at the current Alembic head. "
            "Run `alembic upgrade head` before starting Baton Studio in production mode."
        )


async def init_db() -> None:
    async with engine.begin() as conn:
        if settings.environment == "production":
            await conn.run_sync(_assert_migrations_current)
            return
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_apply_sqlite_compat_migrations)


@asynccontextmanager
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_trace_span("db.session", kind="client"):
        async with async_session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception as exc:
                logger.debug("db_session_rollback", extra={"error": str(exc)})
                await session.rollback()
                raise
