from contextlib import asynccontextmanager
from typing import Any

import asyncpg
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from config import settings
from db.session import acquire_connection, close_pool, init_pool, run_explain_analyze
from engine.ast_parser import UnsafeQueryError, parse_and_validate_sql
from engine.heuristics import generate_diagnostics_and_recommendations
from engine.plan_parser import parse_explain_plan
from engine.simulator import InvalidIndexDDLError, simulate_hypothetical_indexes


PRESET_QUERIES = [
    {
        "id": "composite_filter_sort",
        "title": "1. Customer Order History (Filter + Sort Spill)",
        "description": "Filters orders by customer_id & status and sorts by created_at DESC without a composite index.",
        "sql": (
            "SELECT id, status, total_amount, created_at\n"
            "FROM orders\n"
            "WHERE customer_id = 4821 AND status = 'delivered'\n"
            "ORDER BY created_at DESC\n"
            "LIMIT 25;"
        ),
    },
    {
        "id": "unindexed_fk_join",
        "title": "2. High-Value Enterprise Spend (3-Table Join)",
        "description": "Joins customers -> orders -> order_items across unindexed foreign keys.",
        "sql": (
            "SELECT c.id AS customer_id, c.email, COUNT(DISTINCT o.id) AS order_count, SUM(oi.quantity * oi.unit_price) AS revenue\n"
            "FROM customers c\n"
            "JOIN orders o ON o.customer_id = c.id\n"
            "JOIN order_items oi ON oi.order_id = o.id\n"
            "WHERE c.country_code = 'IN' AND c.tier = 'enterprise'\n"
            "GROUP BY c.id, c.email\n"
            "ORDER BY revenue DESC\n"
            "LIMIT 20;"
        ),
    },
    {
        "id": "cancelled_orders_scan",
        "title": "3. Rare Status Lookup (5% Selectivity Seq Scan)",
        "description": "Searches for 'cancelled' orders (only 5% of rows) across 250k records using a full table scan.",
        "sql": (
            "SELECT id, customer_id, total_amount, created_at\n"
            "FROM orders\n"
            "WHERE status = 'cancelled' AND total_amount > 1500\n"
            "ORDER BY total_amount DESC\n"
            "LIMIT 50;"
        ),
    },
    {
        "id": "product_sales_rollup",
        "title": "4. Category Revenue Breakdown",
        "description": "Aggregates order_items joined with products filtered by category.",
        "sql": (
            "SELECT p.sku, p.category, SUM(oi.quantity) AS units_sold, SUM(oi.quantity * oi.unit_price) AS gross_sales\n"
            "FROM products p\n"
            "JOIN order_items oi ON oi.product_id = p.id\n"
            "WHERE p.category = 'Electronics'\n"
            "GROUP BY p.sku, p.category\n"
            "ORDER BY gross_sales DESC\n"
            "LIMIT 15;"
        ),
    },
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_pool()
    yield
    await close_pool()


app = FastAPI(
    title="QueryLens API",
    description="Visual SQL Execution Profiler & HypoPG Virtual Index Simulator",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ProfileRequest(BaseModel):
    sql: str = Field(..., min_length=1, max_length=20_000)


class SimulateRequest(BaseModel):
    sql: str = Field(..., min_length=1, max_length=20_000)
    index_ddls: list[str] = Field(..., min_length=1, max_length=10)


@app.get("/api/health")
async def health_check() -> dict[str, Any]:
    try:
        async with acquire_connection() as conn:
            hypopg_installed = await conn.fetchval(
                "SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname = 'hypopg');"
            )
            order_count = await conn.fetchval("SELECT COUNT(*) FROM orders;")
        return {
            "status": "ok",
            "hypopg_enabled": bool(hypopg_installed),
            "orders_row_count": int(order_count or 0),
        }
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc


@app.get("/api/presets")
async def get_presets() -> dict[str, Any]:
    return {"presets": PRESET_QUERIES}


@app.post("/api/profile")
async def profile_query(req: ProfileRequest) -> dict[str, Any]:
    try:
        ast_meta = parse_and_validate_sql(req.sql)
    except UnsafeQueryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        raw_explain = await run_explain_analyze(ast_meta.normalized_sql)
    except asyncpg.QueryCanceledError as exc:
        raise HTTPException(
            status_code=408,
            detail=f"Query exceeded {settings.statement_timeout_ms}ms timeout.",
        ) from exc
    except asyncpg.PostgresError as exc:
        raise HTTPException(status_code=400, detail=f"PostgreSQL error: {exc}") from exc

    parsed_plan = parse_explain_plan(raw_explain, analyze=True)
    advisor = generate_diagnostics_and_recommendations(parsed_plan, ast_meta)

    return {
        "normalized_sql": ast_meta.normalized_sql,
        "ast": {
            "tables": ast_meta.tables,
            "filter_columns": ast_meta.filter_columns,
            "join_columns": ast_meta.join_columns,
            "sort_columns": ast_meta.sort_columns,
            "group_columns": ast_meta.group_columns,
        },
        "plan": parsed_plan,
        "diagnostics": advisor["diagnostics"],
        "recommendations": advisor["recommendations"],
    }


@app.post("/api/simulate")
async def simulate_indexes(req: SimulateRequest) -> dict[str, Any]:
    try:
        ast_meta = parse_and_validate_sql(req.sql)
        result = await simulate_hypothetical_indexes(ast_meta.normalized_sql, req.index_ddls)
        return result
    except (UnsafeQueryError, InvalidIndexDDLError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except asyncpg.PostgresError as exc:
        raise HTTPException(status_code=400, detail=f"PostgreSQL simulation error: {exc}") from exc
