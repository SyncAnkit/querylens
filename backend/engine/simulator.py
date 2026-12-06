import json
import re
from typing import Any

from db.session import acquire_connection
from engine.plan_parser import parse_explain_plan

CREATE_INDEX_RE = re.compile(
    r"^CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?"
    r"(?:[a-zA-Z_][a-zA-Z0-9_]*\s+)?ON\s+[a-zA-Z_][a-zA-Z0-9_]*"
    r"(?:\s+USING\s+(?:btree|hash|gin|gist|brin))?\s*\([^;]+\)\s*;?$",
    re.IGNORECASE,
)


class InvalidIndexDDLError(ValueError):
    """Raised when a proposed virtual index DDL is malformed or unsafe."""


def validate_index_ddl(ddl: str) -> str:
    cleaned = ddl.strip()
    if ";" in cleaned[:-1]:
        raise InvalidIndexDDLError("Multiple statements are not permitted in index DDL.")
    if not CREATE_INDEX_RE.match(cleaned):
        raise InvalidIndexDDLError(
            "DDL must be a valid single-statement 'CREATE INDEX ... ON <table> (<columns>)'."
        )
    return cleaned.rstrip(";")


async def simulate_hypothetical_indexes(sql: str, index_ddls: list[str]) -> dict[str, Any]:
    """
    Uses PostgreSQL's HypoPG extension inside a single connection session to measure
    planner cost and scan strategy before and after adding virtual indexes.
    """
    validated_ddls = [validate_index_ddl(ddl) for ddl in index_ddls if ddl.strip()]

    async with acquire_connection() as conn:
        await conn.execute("SELECT hypopg_reset();")
        try:
            # 1. Baseline EXPLAIN (planner cost without physical execution)
            baseline_raw = await conn.fetchval(f"EXPLAIN (FORMAT JSON) {sql}")
            baseline_json = (json.loads(baseline_raw) if isinstance(baseline_raw, str) else baseline_raw)[0]
            baseline_plan = parse_explain_plan(baseline_json, analyze=False)

            # 2. Materialize virtual indexes in session RAM via HypoPG
            created_virtual_indexes: list[dict[str, Any]] = []
            for ddl in validated_ddls:
                row = await conn.fetchrow("SELECT * FROM hypopg_create_index($1);", ddl)
                if row:
                    created_virtual_indexes.append(
                        {
                            "indexrelid": row["indexrelid"],
                            "indexname": row["indexname"],
                            "ddl": ddl,
                        }
                    )

            # 3. Re-run EXPLAIN with virtual indexes visible to the optimizer
            simulated_raw = await conn.fetchval(f"EXPLAIN (FORMAT JSON) {sql}")
            simulated_json = (json.loads(simulated_raw) if isinstance(simulated_raw, str) else simulated_raw)[0]
            simulated_plan = parse_explain_plan(simulated_json, analyze=False)

            virtual_names = {item["indexname"] for item in created_virtual_indexes}
            used_virtual_indexes = [
                n["index_name"]
                for n in simulated_plan["nodes"]
                if n.get("index_name") and n["index_name"] in virtual_names
            ]

            base_cost = baseline_plan["root_total_cost"]
            sim_cost = simulated_plan["root_total_cost"]
            reduction_pct = (
                round(((base_cost - sim_cost) / base_cost) * 100, 1)
                if base_cost > 0
                else 0.0
            )

            return {
                "baseline_total_cost": base_cost,
                "simulated_total_cost": sim_cost,
                "cost_reduction_pct": reduction_pct,
                "index_adopted": len(used_virtual_indexes) > 0,
                "used_virtual_indexes": used_virtual_indexes,
                "created_virtual_indexes": created_virtual_indexes,
                "baseline_scans": baseline_plan["scan_summary"],
                "simulated_scans": simulated_plan["scan_summary"],
                "simulated_plan": simulated_plan,
            }
        finally:
            await conn.execute("SELECT hypopg_reset();")
