"""Fixtures for DB-level tests (`make test-db`).

Runs the full Alembic migration chain against a real test Postgres
(TEST_DATABASE_URL, default physio_ai_test on localhost) and hands each test
a clean session. DB-level guarantees are exercised for real, not simulated
(plan §10).
"""

import asyncio
import os
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app import models  # noqa: F401 — register the full model registry on Base
from app.db.base import Base
from app.jobs import tasks as jobs_tasks
from app.jobs.app import create_procrastinate_app, procrastinate_conninfo

BACKEND_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_TEST_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/physio_ai_test"


def _all_tables() -> str:
    return ", ".join(f'"{t}"' for t in sorted(Base.metadata.tables))


def _test_url() -> str:
    return os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_URL)


@pytest.fixture(scope="session")
def db_url() -> str:
    return _test_url()


@pytest.fixture(scope="session")
def migrated_db(db_url: str) -> str:
    """Create the test database if needed, then apply all migrations."""
    # Point the app settings (and therefore alembic env.py, which builds a
    # fresh Settings()) at the test DB.
    os.environ["DATABASE_URL"] = db_url

    split = urlsplit(db_url)
    admin_dsn = (
        f"postgresql://{split.username}:{split.password}@{split.hostname}:{split.port}/postgres"
    )
    db_name = split.path.lstrip("/")

    async def _create_database() -> None:
        conn = await asyncpg.connect(admin_dsn)
        try:
            exists = await conn.fetchval(
                "SELECT 1 FROM pg_database WHERE datname = $1", db_name
            )
            if not exists:
                await conn.execute(f'CREATE DATABASE "{db_name}"')
        finally:
            await conn.close()

    async def _reset_schema() -> None:
        engine = create_async_engine(db_url)
        async with engine.begin() as conn:
            await conn.execute(text("DROP SCHEMA public CASCADE"))
            await conn.execute(text("CREATE SCHEMA public"))
        await engine.dispose()

    asyncio.run(_create_database())
    asyncio.run(_reset_schema())

    alembic_cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    command.upgrade(alembic_cfg, "head")
    return db_url


@pytest.fixture
async def db_session(migrated_db: str) -> AsyncIterator[AsyncSession]:
    """A session on the migrated test DB; truncates all data after each test.

    TRUNCATE does not fire the append-only row triggers on audit_log, and it
    is only ever pointed at the throwaway test database.
    """
    engine = create_async_engine(migrated_db)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE TABLE {_all_tables()} CASCADE"))
    await engine.dispose()


@pytest.fixture
def queue_app(migrated_db: str) -> Any:
    """A Procrastinate app on the migrated test DB with all tasks registered."""
    return create_procrastinate_app(procrastinate_conninfo(migrated_db))


@pytest.fixture
async def worker_session_factory(
    migrated_db: str, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[Any]:
    # Created inside the test's event loop (an asyncpg engine binds to the
    # loop it first runs on), and pointed at the migrated test database.
    engine = create_async_engine(migrated_db)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(jobs_tasks, "async_session_factory", factory)
    yield factory
    await engine.dispose()


@pytest.fixture
async def clinics(db_session: AsyncSession) -> AsyncIterator[tuple[Any, Any]]:
    from app.models import Clinic

    made: list[Clinic] = []
    for _ in range(2):
        clinic = Clinic(name=f"clinic-{uuid.uuid4().hex[:8]}", timezone="UTC")
        db_session.add(clinic)
        made.append(clinic)
    await db_session.flush()
    yield made[0], made[1]


@pytest.fixture
async def clinician_a(db_session: AsyncSession, clinics: Any) -> Any:
    from tests.db.helpers import make_user

    from app.models.enums import UserRole

    return await make_user(
        db_session,
        email=f"cl-a-{uuid.uuid4().hex[:6]}@example.com",
        role=UserRole.CLINICIAN,
        clinic=clinics[0],
    )
