import pytest

from engine.ast_parser import UnsafeQueryError, parse_and_validate_sql
from engine.heuristics import generate_diagnostics_and_recommendations
from engine.plan_parser import parse_explain_plan
from engine.simulator import InvalidIndexDDLError, validate_index_ddl


def test_ast_parser_extracts_alias_resolved_columns():
    sql = '''
    SELECT o.id, c.email
    FROM orders o
    JOIN customers c ON o.customer_id = c.id
    WHERE o.status = 'delivered' AND c.tier = 'pro'
    ORDER BY o.created_at DESC
    '''
    meta = parse_and_validate_sql(sql)
    assert meta.tables["o"] == "orders"
    assert meta.tables["c"] == "customers"
    assert "status" in meta.filter_columns["orders"]
    assert "tier" in meta.filter_columns["customers"]
    assert "customer_id" in meta.join_columns["orders"]
    assert "created_at" in meta.sort_columns["orders"]


@pytest.mark.parametrize(
    "bad_sql",
    [
        "",
        "DELETE FROM orders WHERE id = 1;",
        "UPDATE orders SET status = 'shipped';",
        "DROP TABLE orders;",
        "SELECT * FROM orders; DROP TABLE customers;",
        "WITH del AS (DELETE FROM orders RETURNING *) SELECT * FROM del;",
    ],
)
def test_ast_parser_blocks_unsafe_sql(bad_sql: str):
    with pytest.raises(UnsafeQueryError):
        parse_and_validate_sql(bad_sql)


def test_plan_parser_self_time_and_heuristics():
    sample_explain = {
        "Planning Time": 0.42,
        "Execution Time": 120.5,
        "Plan": {
            "Node Type": "Sort",
            "Startup Cost": 14500.0,
            "Total Cost": 14550.0,
            "Plan Rows": 10,
            "Actual Rows": 2500,
            "Actual Loops": 1,
            "Actual Total Time": 120.0,
            "Sort Key": ["created_at DESC"],
            "Sort Method": "external merge Disk",
            "Shared Hit Blocks": 900,
            "Shared Read Blocks": 100,
            "Plans": [
                {
                    "Node Type": "Seq Scan",
                    "Relation Name": "orders",
                    "Alias": "orders",
                    "Startup Cost": 0.0,
                    "Total Cost": 12000.0,
                    "Plan Rows": 10,
                    "Actual Rows": 2500,
                    "Actual Loops": 1,
                    "Actual Total Time": 95.0,
                    "Rows Removed by Filter": 247500,
                    "Filter": "((customer_id = 4821) AND (status = 'delivered'))",
                    "Shared Hit Blocks": 900,
                    "Shared Read Blocks": 100,
                }
            ],
        },
    }

    parsed = parse_explain_plan(sample_explain, analyze=True)
    assert len(parsed["nodes"]) == 2
    assert len(parsed["edges"]) == 1

    sort_node = parsed["nodes"][0]
    scan_node = parsed["nodes"][1]

    assert sort_node["exclusive_self_time_ms"] == 25.0
    assert scan_node["exclusive_self_time_ms"] == 95.0
    assert scan_node["is_cardinality_misestimate"] is True
    assert scan_node["cache_hit_pct"] == 90.0

    ast_meta = parse_and_validate_sql(
        "SELECT id FROM orders WHERE customer_id = 4821 AND status = 'delivered' ORDER BY created_at DESC"
    )
    advisor = generate_diagnostics_and_recommendations(parsed, ast_meta)
    assert len(advisor["diagnostics"]) >= 2
    assert any("CREATE INDEX" in rec["ddl"] and "orders" in rec["ddl"] for rec in advisor["recommendations"])


def test_validate_index_ddl():
    valid = validate_index_ddl("CREATE INDEX idx_orders_cust ON orders (customer_id, created_at DESC);")
    assert valid == "CREATE INDEX idx_orders_cust ON orders (customer_id, created_at DESC)"

    with pytest.raises(InvalidIndexDDLError):
        validate_index_ddl("DROP INDEX idx_orders_cust;")
