from typing import Any


def parse_explain_plan(explain_root: dict[str, Any], analyze: bool = True) -> dict[str, Any]:
    """
    Converts PostgreSQL EXPLAIN (FORMAT JSON) output into a flat DAG of nodes and edges.
    When analyze=True, calculates loop-adjusted exclusive self-time and cardinality drift.
    """
    root_plan = explain_root.get("Plan", {})
    execution_time_ms = float(explain_root.get("Execution Time", 0.0))
    planning_time_ms = float(explain_root.get("Planning Time", 0.0))

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    counter = 0

    def walk(plan_node: dict[str, Any], parent_id: str | None = None, depth: int = 0) -> float:
        nonlocal counter
        node_id = f"node_{counter}"
        counter += 1

        if parent_id is not None:
            edges.append(
                {
                    "id": f"edge_{node_id}_{parent_id}",
                    "source": node_id,
                    "target": parent_id,
                }
            )

        children = plan_node.get("Plans", [])
        children_total_ms = 0.0
        for child in children:
            children_total_ms += walk(child, parent_id=node_id, depth=depth + 1)

        loops = int(plan_node.get("Actual Loops", 1)) if analyze else 1
        per_loop_ms = float(plan_node.get("Actual Total Time", 0.0)) if analyze else 0.0
        node_total_ms = per_loop_ms * max(1, loops)
        exclusive_self_ms = max(0.0, node_total_ms - children_total_ms) if analyze else 0.0

        plan_rows = int(plan_node.get("Plan Rows", 0))
        actual_rows = int(plan_node.get("Actual Rows", 0)) if analyze else None

        drift_ratio = 1.0
        if analyze and actual_rows is not None:
            if plan_rows == 0 and actual_rows > 0:
                drift_ratio = float(actual_rows)
            elif actual_rows == 0 and plan_rows > 0:
                drift_ratio = float(plan_rows)
            elif plan_rows > 0 and actual_rows > 0:
                drift_ratio = max(actual_rows / plan_rows, plan_rows / actual_rows)

        shared_hit = int(plan_node.get("Shared Hit Blocks", 0))
        shared_read = int(plan_node.get("Shared Read Blocks", 0))
        total_blocks = shared_hit + shared_read
        cache_hit_pct = round((shared_hit / total_blocks) * 100, 1) if total_blocks > 0 else 100.0

        node_record = {
            "id": node_id,
            "depth": depth,
            "node_type": plan_node.get("Node Type", "Unknown"),
            "relation_name": plan_node.get("Relation Name"),
            "alias": plan_node.get("Alias"),
            "index_name": plan_node.get("Index Name"),
            "join_type": plan_node.get("Join Type"),
            "startup_cost": round(float(plan_node.get("Startup Cost", 0.0)), 2),
            "total_cost": round(float(plan_node.get("Total Cost", 0.0)), 2),
            "plan_rows": plan_rows,
            "actual_rows": actual_rows,
            "actual_loops": loops if analyze else None,
            "node_total_time_ms": round(node_total_ms, 3),
            "exclusive_self_time_ms": round(exclusive_self_ms, 3),
            "rows_removed_by_filter": int(plan_node.get("Rows Removed by Filter", 0)),
            "filter": plan_node.get("Filter"),
            "index_cond": plan_node.get("Index Cond"),
            "hash_cond": plan_node.get("Hash Cond"),
            "sort_key": plan_node.get("Sort Key"),
            "sort_method": plan_node.get("Sort Method"),
            "shared_hit_blocks": shared_hit,
            "shared_read_blocks": shared_read,
            "cache_hit_pct": cache_hit_pct,
            "drift_ratio": round(drift_ratio, 1),
            "is_cardinality_misestimate": bool(analyze and drift_ratio >= 10.0 and max(plan_rows, actual_rows or 0) >= 500),
        }
        nodes.append(node_record)
        return node_total_ms

    root_total_ms = walk(root_plan)
    effective_total_ms = max(execution_time_ms, root_total_ms, 0.001)

    for node in nodes:
        node["time_share_pct"] = (
            round(min(100.0, (node["exclusive_self_time_ms"] / effective_total_ms) * 100), 1)
            if analyze
            else 0.0
        )

    # Sort nodes in top-down order (node_0 first)
    nodes.sort(key=lambda n: int(n["id"].split("_")[1]))

    scan_summary = [
        {
            "node_type": n["node_type"],
            "relation": n["relation_name"] or n["index_name"] or "intermediate",
            "index_name": n["index_name"],
            "total_cost": n["total_cost"],
        }
        for n in nodes
        if "Scan" in n["node_type"]
    ]

    return {
        "planning_time_ms": round(planning_time_ms, 3),
        "execution_time_ms": round(execution_time_ms, 3),
        "root_total_cost": round(float(root_plan.get("Total Cost", 0.0)), 2),
        "nodes": nodes,
        "edges": edges,
        "scan_summary": scan_summary,
    }
