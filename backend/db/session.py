import json
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

import asyncpg

from config import settings

_pool: asyncpg.Pool | None = None


async def init_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            dsn=settings.database_url,
            min_size=2,
            max_size=10,
            command_timeout=max(10, settings.statement_timeout_ms / 1000 + 5),
        )
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


@asynccontextmanager
async def acquire_connection() -> AsyncIterator[asyncpg.Connection]:
    pool = await init_pool()
    async with pool.acquire() as conn:
        yield conn


async def run_explain_analyze(sql: str) -> dict[str, Any]:
    """
    Executes EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) inside a rolled-back
    read-only transaction with a strict statement_timeout.
    """
    async with acquire_connection() as conn:
        tx = conn.transaction(readonly=True)
        await tx.start()
        try:
            await conn.execute(f"SET LOCAL statement_timeout = '{settings.statement_timeout_ms}ms';")
            raw_json = await conn.fetchval(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}")
            parsed = json.loads(raw_json) if isinstance(raw_json, str) else raw_json
            return parsed[0]
        finally:
            await tx.rollback()
