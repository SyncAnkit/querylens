from dataclasses import dataclass, field
import sqlglot
from sqlglot import exp


FORBIDDEN_EXPRESSIONS = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Alter,
    exp.Create,
    exp.TruncateTable,
    exp.Command,
    exp.Grant,
    exp.Revoke,
    exp.Merge,
    exp.Set,
    exp.Copy,
)


class UnsafeQueryError(ValueError):
    """Raised when a query is invalid, multi-statement, or non-read-only."""


@dataclass
class QueryASTMetadata:
    normalized_sql: str
    tables: dict[str, str] = field(default_factory=dict)  # alias -> real_table_name
    filter_columns: dict[str, list[str]] = field(default_factory=dict)  # table -> [cols]
    join_columns: dict[str, list[str]] = field(default_factory=dict)    # table -> [cols]
    sort_columns: dict[str, list[str]] = field(default_factory=dict)    # table -> [cols]
    group_columns: dict[str, list[str]] = field(default_factory=dict)   # table -> [cols]


def _add_unique(mapping: dict[str, list[str]], table: str, col: str) -> None:
    if not table or not col:
        return
    cols = mapping.setdefault(table, [])
    if col not in cols:
        cols.append(col)


def parse_and_validate_sql(raw_sql: str) -> QueryASTMetadata:
    """
    Parses SQL in Postgres dialect, rejects multi-statement or mutating queries,
    and extracts table-resolved filter, join, group, and sort columns.
    """
    cleaned = raw_sql.strip().rstrip(";").strip()
    if not cleaned:
        raise UnsafeQueryError("SQL query cannot be empty.")

    try:
        statements = sqlglot.parse(cleaned, read="postgres")
    except sqlglot.errors.ParseError as exc:
        raise UnsafeQueryError(f"SQL syntax error: {exc}") from exc

    statements = [stmt for stmt in statements if stmt is not None]
    if len(statements) != 1:
        raise UnsafeQueryError("Only a single SELECT statement is allowed.")

    tree = statements[0]

    # Ensure no mutating nodes appear anywhere (including inside CTEs)
    for node in tree.walk():
        if isinstance(node, FORBIDDEN_EXPRESSIONS):
            raise UnsafeQueryError(
                f"Mutating or administrative SQL operation '{node.__class__.__name__}' is forbidden."
            )

    if not isinstance(tree, (exp.Select, exp.Union, exp.Subquery)):
        raise UnsafeQueryError("Only read-only SELECT / WITH queries are permitted.")

    # Collect CTE names so they are not mistaken for physical tables
    cte_names: set[str] = set()
    for cte in tree.find_all(exp.CTE):
        if cte.alias:
            cte_names.add(cte.alias.lower())

    alias_to_table: dict[str, str] = {}
    for tbl in tree.find_all(exp.Table):
        real_name = tbl.name.lower()
        if not real_name or real_name in cte_names:
            continue
        alias_name = (tbl.alias or real_name).lower()
        alias_to_table[alias_name] = real_name
        alias_to_table.setdefault(real_name, real_name)

    default_table = next(iter(set(alias_to_table.values())), "") if len(set(alias_to_table.values())) == 1 else ""

    def resolve_column(col_expr: exp.Column) -> tuple[str, str]:
        col_name = col_expr.name.lower()
        tbl_ref = col_expr.table.lower() if col_expr.table else ""
        if tbl_ref and tbl_ref in alias_to_table:
            return alias_to_table[tbl_ref], col_name
        return default_table, col_name

    meta = QueryASTMetadata(
        normalized_sql=tree.sql(dialect="postgres"),
        tables=alias_to_table,
    )

    # 1. WHERE clause filter columns
    for where in tree.find_all(exp.Where):
        for col in where.find_all(exp.Column):
            tbl, col_name = resolve_column(col)
            _add_unique(meta.filter_columns, tbl, col_name)

    # 2. JOIN ON columns
    for join in tree.find_all(exp.Join):
        on_clause = join.args.get("on")
        if on_clause:
            for col in on_clause.find_all(exp.Column):
                tbl, col_name = resolve_column(col)
                _add_unique(meta.join_columns, tbl, col_name)

    # 3. ORDER BY columns
    for order in tree.find_all(exp.Order):
        for col in order.find_all(exp.Column):
            tbl, col_name = resolve_column(col)
            _add_unique(meta.sort_columns, tbl, col_name)

    # 4. GROUP BY columns
    for group in tree.find_all(exp.Group):
        for col in group.find_all(exp.Column):
            tbl, col_name = resolve_column(col)
            _add_unique(meta.group_columns, tbl, col_name)

    return meta
