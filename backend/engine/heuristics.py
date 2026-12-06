import re
from typing import Any

from engine.ast_parser import QueryASTMetadata


SAFE_IDENT_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")


def _sanitize_cols(cols: list[str]) -> list[str]:
    return [c for c in cols if SAFE_IDENT_RE.match(c) and c != "id"]


def generate_diagnostics_and_recommendations(
    parsed_plan: dict[str, Any],
    ast_meta: QueryASTMetadata,
) -> dict[str, Any]:
    """
    Inspects normalized execution nodes + SQL AST columns to surface actionable
    performance bottlenecks and candidate CREATE INDEX DDL statements.
    """
    diagnostics: list[dict[str, Any]] = []
    recommendations: list[dict[str, Any]] = []
    seen_ddls: set[str] = set()

    def add_index_recommendation(
        table: str,
        columns: list[str],
        reason: str,
        impact: str,
    ) -> None:
        clean_cols = _sanitize_cols(columns)
        if not SAFE_IDENT_RE.match(table) or not clean_cols:
            return
        col_list = ", ".join(clean_cols)
        idx_name = f"idx_{table}_{'_'.join(clean_cols)}"[:60]
        ddl = f"CREATE INDEX {idx_name} ON {table} ({col_list});"
        if ddl in seen_ddls:
            return
        seen_ddls.add(ddl)
        recommendations.append(
            {
                "id": f"rec_{len(recommendations) + 1}",
                "table": table,
                "columns": clean_cols,
                "ddl": ddl,
                "reason": reason,
                "estimated_impact": impact,
            }
        )

    for node in parsed_plan.get("nodes", []):
        node_type = node["node_type"]
        table = node.get("relation_name") or ""
        actual_rows = node.get("actual_rows") or 0
        removed_rows = node.get("rows_removed_by_filter") or 0
        total_scanned = actual_rows + removed_rows

        # 1. High-volume Sequential Scan with selective filter
        if node_type == "Seq Scan" and table:
            filter_cols = ast_meta.filter_columns.get(table, [])
            join_cols = ast_meta.join_columns.get(table, [])
            sort_cols = ast_meta.sort_columns.get(table, [])

            if total_scanned >= 5_000 and removed_rows > actual_rows * 3:
                selectivity_pct = round((removed_rows / max(1, total_scanned)) * 100, 1)
                diagnostics.append(
                    {
                        "node_id": node["id"],
                        "severity": "high",
                        "title": f"Selective Seq Scan on '{table}'",
                        "detail": (
                            f"Scanned {total_scanned:,} rows and discarded {removed_rows:,} "
                            f"({selectivity_pct}% waste) due to missing index."
                        ),
                    }
                )
                candidate_cols = list(dict.fromkeys(filter_cols + sort_cols))
                if candidate_cols:
                    add_index_recommendation(
                        table=table,
                        columns=candidate_cols,
                        reason=f"Eliminates full scan discarding {selectivity_pct}% of rows on '{table}'.",
                        impact="High",
                    )

            # Unindexed join key on inner table
            if join_cols and total_scanned >= 5_000:
                diagnostics.append(
                    {
                        "node_id": node["id"],
                        "severity": "medium",
                        "title": f"Unindexed Join Key on '{table}'",
                        "detail": (
                            f"Table '{table}' ({total_scanned:,} rows) was scanned sequentially "
                            f"for join column(s): {', '.join(join_cols)}."
                        ),
                    }
                )
                candidate_cols = list(dict.fromkeys(join_cols + filter_cols))
                add_index_recommendation(
                    table=table,
                    columns=candidate_cols,
                    reason=f"Speeds up join lookup on '{table}({', '.join(candidate_cols)})'.",
                    impact="High",
                )

        # 2. Disk-spilling Sort or High-cost Sort
        if node_type == "Sort":
            sort_method = node.get("sort_method") or ""
            is_disk = "disk" in sort_method.lower() or "external" in sort_method.lower()
            if is_disk or node.get("time_share_pct", 0) >= 25.0:
                diagnostics.append(
                    {
                        "node_id": node["id"],
                        "severity": "high" if is_disk else "medium",
                        "title": "Expensive Sort Operation" + (" (Spilled to Disk)" if is_disk else ""),
                        "detail": (
                            f"Sort used '{sort_method or 'in-memory sort'}' and consumed "
                            f"{node['exclusive_self_time_ms']} ms ({node['time_share_pct']}% of query time)."
                        ),
                    }
                )
                for tbl, s_cols in ast_meta.sort_columns.items():
                    f_cols = ast_meta.filter_columns.get(tbl, [])
                    combined = list(dict.fromkeys(f_cols + s_cols))
                    if combined:
                        add_index_recommendation(
                            table=tbl,
                            columns=combined,
                            reason=f"Provides pre-sorted index order for ORDER BY on '{tbl}'.",
                            impact="High" if is_disk else "Medium",
                        )

        # 3. Cardinality Misestimation
        if node.get("is_cardinality_misestimate"):
            diagnostics.append(
                {
                    "node_id": node["id"],
                    "severity": "medium",
                    "title": f"Row Estimate Drift ({node['drift_ratio']}x)",
                    "detail": (
                        f"Planner estimated {node['plan_rows']:,} rows on {node_type}, "
                        f"but actual execution produced {actual_rows:,} rows."
                    ),
                }
            )

    # Fallback: if AST found filter/join columns on large tables with no recommendations yet
    if not recommendations:
        for tbl in set(ast_meta.tables.values()):
            combined = list(
                dict.fromkeys(
                    ast_meta.filter_columns.get(tbl, [])
                    + ast_meta.join_columns.get(tbl, [])
                    + ast_meta.sort_columns.get(tbl, [])
                )
            )
            if combined:
                add_index_recommendation(
                    table=tbl,
                    columns=combined,
                    reason=f"Covers WHERE/JOIN/ORDER BY predicates referencing '{tbl}'.",
                    impact="Medium",
                )

    return {
        "diagnostics": diagnostics,
        "recommendations": recommendations,
    }
