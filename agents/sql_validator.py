# import re
# import sqlglot
# import sqlglot.expressions as exp

# from agents.schema_service import get_database_metadata

# # ── Constants ───────────────────────────────────────────────
# FORBIDDEN_KEYWORDS = [
#     "INSERT", "UPDATE", "DELETE", "DROP",
#     "ALTER", "TRUNCATE", "CREATE", "REPLACE",
#     "GRANT", "REVOKE", "SHOW", "DESCRIBE", "SET", 
#     "CALL", "EXECUTE", "RENAME", "LOAD", "OUTFILE", "DUMPFILE"
# ]

# MAX_ROWS_LIMIT = 500

# _NUMERIC_TYPES = {
#     "int", "bigint", "smallint", "tinyint", "mediumint",
#     "decimal", "numeric", "float", "double",
# }

# _AGG_FUNCTIONS = {"count", "sum", "avg", "max", "min"}


# # ── Helpers ─────────────────────────────────────────────────

# def _meta_lower() -> dict:
#     raw = get_database_metadata()
#     return {k.lower(): v for k, v in raw.items()}


# def _numeric_cols(meta: dict, tables: list[str]) -> set[str]:
#     out = set()
#     for t in tables:
#         if t in meta:
#             for col, dtype in meta[t].get("columns", {}).items():
#                 if dtype.lower().split("(")[0] in _NUMERIC_TYPES:
#                     out.add(col.lower())
#     return out


# def _all_valid_fk_pairs(meta: dict) -> set[tuple[str, str]]:
#     pairs: set[tuple[str, str]] = set()
#     for tname, tinfo in meta.items():
#         for fk in tinfo.get("foreign_keys", []):
#             col = fk.get("column")
#             ref_tbl = fk.get("references_table")
#             ref_col = fk.get("references_column")
#             if col and ref_tbl and ref_col:
#                 pairs.add((f"{tname}.{col}".lower(),
#                            f"{ref_tbl}.{ref_col}".lower()))
#                 pairs.add((f"{ref_tbl}.{ref_col}".lower(),
#                            f"{tname}.{col}".lower()))

#     # Implicit FK inference: column named `foo_id` implies join to `foo.id`
#     valid_tables = set(meta.keys())
#     for tname, tinfo in meta.items():
#         for col in tinfo.get("columns", {}).keys():
#             col_lower = col.lower()
#             if col_lower.endswith("_id"):
#                 implied_table = col_lower[:-3]  # strip _id
#                 if implied_table in valid_tables:
#                     pairs.add((f"{tname}.{col_lower}", f"{implied_table}.id"))
#                     pairs.add((f"{implied_table}.id", f"{tname}.{col_lower}"))

#     return pairs


# # Natural-key columns that identify the same entity across multiple tables/views
# # without a formal FK declaration (e.g. roll_no appears in student_profile,
# # v_student_gpa, v_student_full, v_fee_defaulters, v_transport_allocation).
# # JOINs on these column names are always considered valid.
# IMPLICIT_NATURAL_KEYS: set[str] = {"roll_no"}


# def _is_agg_func(node) -> bool:
#     return isinstance(node, (exp.Count, exp.Sum, exp.Avg, exp.Max, exp.Min)) or (
#         isinstance(node, exp.Anonymous)
#         and node.name.lower() in _AGG_FUNCTIONS
#     )


# def _contains_agg(node) -> bool:
#     for f in node.find_all(exp.Count, exp.Sum, exp.Avg, exp.Max, exp.Min, exp.Anonymous):
#         if _is_agg_func(f):
#             anc, in_sub = f.parent, False
#             while anc is not None:
#                 if isinstance(anc, exp.Subquery) and anc is not node:
#                     in_sub = True
#                     break
#                 anc = anc.parent
#             if not in_sub:
#                 return True
#     return False


# def _in_subquery(node) -> bool:
#     anc = node.parent
#     while anc is not None:
#         if isinstance(anc, exp.Subquery):
#             return True
#         anc = anc.parent
#     return False


# # ── Main validator ──────────────────────────────────────────

# def validate_sql(sql: str) -> tuple[bool, str]:

#     if not sql or not sql.strip():
#         return False, "Empty query"

#     sql = sql.strip()
#     sql_upper = sql.upper()

#     if not sql_upper.startswith("SELECT"):
#         return False, "Only SELECT queries allowed"

#     if re.search(r"SELECT\s+\*", sql_upper):
#         return False, "SELECT * not allowed — list columns explicitly"

#     for kw in FORBIDDEN_KEYWORDS:
#         if re.search(rf"\b{kw}\b", sql_upper):
#             return False, f"Forbidden keyword: {kw}"

#     if len([s for s in sql.split(";") if s.strip()]) > 1:
#         return False, "Multiple SQL statements not allowed"

#     if len(sql) > 10_000:
#         return False, "Query too large"

#     if "--" in sql or "/*" in sql or "*/" in sql:
#         return False, "SQL comments not allowed"

#     try:
#         parsed = sqlglot.parse_one(sql, dialect="mysql")
#     except Exception as e:
#         return False, f"Invalid SQL syntax: {e}"

#     meta = _meta_lower()
#     valid_tables = set(meta.keys())

#     # Build alias → real table name map
#     alias_map = {}
#     for t in parsed.find_all(exp.Table):
#         if t.name:
#             alias = (t.alias or t.name).lower()
#             alias_map[alias] = t.name.lower()

#     found_tables = list(set(alias_map.values()))

#     for t in found_tables:
#         if t not in valid_tables:
#             return False, f"Table not found in schema: '{t}'"

#     valid_columns: set[str] = set()
#     for t in found_tables:
#         if t in meta:
#             valid_columns.update(c.lower() for c in meta[t]["columns"])

#     numeric_cols = _numeric_cols(meta, found_tables)
#     fk_pairs = _all_valid_fk_pairs(meta)

#     print("\nFK PAIRS FOUND:", len(fk_pairs))
#     print(fk_pairs)

#     select_node = parsed.find(exp.Select)
#     select_aliases: set[str] = set()

#     if select_node:
#         for expr in select_node.expressions:
#             if isinstance(expr, exp.Alias) and expr.alias:
#                 select_aliases.add(expr.alias.lower())

#     for col in parsed.find_all(exp.Column):
#         col_name = col.name.lower()
#         if not col_name or col_name == "*":
#             continue
#         if isinstance(col.parent, exp.Alias):
#             continue
#         if col_name in select_aliases:
#             continue
#         if _in_subquery(col):
#             continue
#         if col_name not in valid_columns:
#             in_where = False
#             anc = col.parent
#             while anc is not None:
#                 if isinstance(anc, exp.Where):
#                     in_where = True
#                     break
#                 anc = anc.parent
                
#             if in_where:
#                 return False, f"COLUMN_NOT_IN_DB: Column not found in schema: '{col_name}'"
#             return False, f"Column not found in schema: '{col_name}'"

#     for join in parsed.find_all(exp.Join):
#         on_clause = join.args.get("on")
#         if on_clause is None:
#             continue

#         eq_nodes = list(on_clause.find_all(exp.EQ))
#         if not eq_nodes:
#             continue

#         join_is_valid = False

#         for eq in eq_nodes:
#             left = eq.left
#             right = eq.right

#             if not (isinstance(left, exp.Column) and isinstance(right, exp.Column)):
#                 join_is_valid = True
#                 break

#             left_tbl = alias_map.get((left.table or "").lower(), (left.table or "").lower())
#             right_tbl = alias_map.get((right.table or "").lower(), (right.table or "").lower())
#             left_col = left.name.lower()
#             right_col = right.name.lower()

#             # Natural-key short-circuit: roll_no (and similar) join any table
#             if left_col == right_col and left_col in IMPLICIT_NATURAL_KEYS:
#                 join_is_valid = True
#                 break

#             if left_tbl and right_tbl:
#                 pair_a = (f"{left_tbl}.{left_col}", f"{right_tbl}.{right_col}")
#                 pair_b = (f"{right_tbl}.{right_col}", f"{left_tbl}.{left_col}")

#                 if pair_a in fk_pairs or pair_b in fk_pairs:
#                     join_is_valid = True
#                     break
#             else:
#                 for (l, r) in fk_pairs:
#                     if l.split(".")[-1] == left_col and r.split(".")[-1] == right_col:
#                         join_is_valid = True
#                         break
#                     if l.split(".")[-1] == right_col and r.split(".")[-1] == left_col:
#                         join_is_valid = True
#                         break

#                 if join_is_valid:
#                     break

#         if not join_is_valid:
#             if len(fk_pairs) == 0:
#                 continue

#             joined_tbl = join.find(exp.Table)
#             tname = joined_tbl.name if joined_tbl else "unknown"

#             return (
#                 False,
#                 f"Invalid join: no FK relationship found for join on table '{tname}'. "
#                 f"Only joins using defined foreign-key paths are allowed."
#             )

#     has_agg_kw = bool(re.search(r"\b(COUNT|SUM|AVG|MAX|MIN)\s*\(", sql_upper))
#     has_group = "GROUP BY" in sql_upper
#     has_order = "ORDER BY" in sql_upper
#     has_distinct = "DISTINCT" in sql_upper
#     has_having = "HAVING" in sql_upper
#     has_limit = bool(re.search(r"\bLIMIT\b", sql_upper))

#     bare_aggregate = has_agg_kw and not has_group

#     if select_node and has_agg_kw:

#         where_node = parsed.find(exp.Where)
#         if where_node:
#             for func in where_node.find_all(
#                 exp.Count, exp.Sum, exp.Avg, exp.Max, exp.Min, exp.Anonymous
#             ):
#                 if _is_agg_func(func):

#                     if _in_subquery(func):
#                         continue

#                     return False, "Aggregate function found in WHERE clause. Move to HAVING."

#         # FIXED INDENTATION BLOCK (THIS WAS BROKEN)
#         for func in parsed.find_all(exp.Sum, exp.Avg):

#             # Allow AVG(CASE...) and SUM(CASE...)
#             if func.find(exp.Case):
#                 continue

#             for col in func.find_all(exp.Column):
#                 col_name = col.name.lower()

#                 if col_name in valid_columns and col_name not in numeric_cols:
#                     return False, (
#                         f"Cannot apply SUM/AVG to non-numeric column '{col_name}'."
#                     )

#         if has_group:
#             group_node = parsed.find(exp.Group)
#             group_refs: set[str] = set()

#             if group_node:
#                 for col in group_node.find_all(exp.Column):
#                     group_refs.add(col.name.lower())
#                 for ident in group_node.find_all(exp.Identifier):
#                     group_refs.add(ident.name.lower())

#             for expr in select_node.expressions:
#                 inner = expr.args.get("this", expr) if isinstance(expr, exp.Alias) else expr

#                 if _is_agg_func(inner) or _contains_agg(inner):
#                     continue

#                 if isinstance(inner, exp.Column):
#                     if inner.name.lower() not in group_refs:
#                         return False, f"Column '{inner.name}' missing in GROUP BY"

#     if has_having and not has_group:
#         return False, "HAVING clause requires GROUP BY."

#     if has_order:
#         order_node = parsed.find(exp.Order)
#         if order_node:
#             for ordered in order_node.find_all(exp.Column):
#                 col_name = ordered.name.lower()
#                 if col_name not in valid_columns and col_name not in select_aliases:
#                     return False, f"ORDER BY references invalid column '{col_name}'"

#     ranking_hints = re.search(
#         r"\b(top|highest|lowest|best|worst|most|least|rank)\b",
#         sql,
#         re.IGNORECASE
#     )

#     if ranking_hints and not has_limit:
#         return False, "Ranking query missing LIMIT"
#     if ranking_hints and not has_order:
#         return False, "Ranking query missing ORDER BY"

#     if not has_limit and not bare_aggregate:
#         return False, "LIMIT required"
#     if has_order and not has_limit:
#         return False, "ORDER BY requires LIMIT"
#     if has_distinct and not has_limit:
#         return False, "DISTINCT requires LIMIT"
#     if has_group and not has_limit:
#         return False, "GROUP BY requires LIMIT"

#     m = re.search(r"\bLIMIT\s+(\d+)", sql_upper)
#     if m and int(m.group(1)) > MAX_ROWS_LIMIT:
#         return False, f"LIMIT exceeds {MAX_ROWS_LIMIT}"

#     return True, "Valid query"
import logging
import re
import sqlglot
import sqlglot.expressions as exp

log = logging.getLogger(__name__)

from agents.schema_service import get_database_metadata

# ── Constants ───────────────────────────────────────────────
FORBIDDEN_KEYWORDS = [
    "INSERT", "UPDATE", "DELETE", "DROP",
    "ALTER", "TRUNCATE", "CREATE", "REPLACE",
    "GRANT", "REVOKE", "SHOW", "DESCRIBE", "SET", 
    "CALL", "EXECUTE", "RENAME", "LOAD", "OUTFILE", "DUMPFILE"
]

MAX_ROWS_LIMIT = 500

_NUMERIC_TYPES = {
    "int", "bigint", "smallint", "tinyint", "mediumint",
    "decimal", "numeric", "float", "double",
}

_AGG_FUNCTIONS = {"count", "sum", "avg", "max", "min"}


# ── Helpers ─────────────────────────────────────────────────

def _meta_lower() -> dict:
    raw = get_database_metadata()
    return {k.lower(): v for k, v in raw.items()}


def _numeric_cols(meta: dict, tables: list[str]) -> set[str]:
    out = set()
    for t in tables:
        if t in meta:
            for col, dtype in meta[t].get("columns", {}).items():
                if dtype.lower().split("(")[0] in _NUMERIC_TYPES:
                    out.add(col.lower())
    return out


def _all_valid_fk_pairs(meta: dict) -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for tname, tinfo in meta.items():
        for fk in tinfo.get("foreign_keys", []):
            col = fk.get("column")
            ref_tbl = fk.get("references_table")
            ref_col = fk.get("references_column")
            if col and ref_tbl and ref_col:
                pairs.add((f"{tname}.{col}".lower(),
                           f"{ref_tbl}.{ref_col}".lower()))
                pairs.add((f"{ref_tbl}.{ref_col}".lower(),
                           f"{tname}.{col}".lower()))

    # Implicit FK inference: column named `foo_id` implies join to `foo.id`
    valid_tables = set(meta.keys())
    for tname, tinfo in meta.items():
        for col in tinfo.get("columns", {}).keys():
            col_lower = col.lower()
            if col_lower.endswith("_id"):
                implied_table = col_lower[:-3]  # strip _id
                if implied_table in valid_tables:
                    pairs.add((f"{tname}.{col_lower}", f"{implied_table}.id"))
                    pairs.add((f"{implied_table}.id", f"{tname}.{col_lower}"))

    return pairs


# Natural-key columns that identify the same entity across multiple tables/views
# without a formal FK declaration (e.g. roll_no appears in student_profile,
# v_student_gpa, v_student_full, v_fee_defaulters, v_transport_allocation).
# JOINs on these column names are always considered valid.
IMPLICIT_NATURAL_KEYS: set[str] = {"roll_no"}


def _is_agg_func(node) -> bool:
    return isinstance(node, (exp.Count, exp.Sum, exp.Avg, exp.Max, exp.Min)) or (
        isinstance(node, exp.Anonymous)
        and node.name.lower() in _AGG_FUNCTIONS
    )


def _contains_agg(node) -> bool:
    for f in node.find_all(exp.Count, exp.Sum, exp.Avg, exp.Max, exp.Min, exp.Anonymous):
        if _is_agg_func(f):
            anc, in_sub = f.parent, False
            while anc is not None:
                if isinstance(anc, exp.Subquery) and anc is not node:
                    in_sub = True
                    break
                anc = anc.parent
            if not in_sub:
                return True
    return False


def _in_subquery(node) -> bool:
    anc = node.parent
    while anc is not None:
        if isinstance(anc, exp.Subquery):
            return True
        anc = anc.parent
    return False


# ── Main validator ──────────────────────────────────────────

def validate_sql(sql: str) -> tuple[bool, str]:

    if not sql or not sql.strip():
        return False, "Empty query"

    sql = sql.strip()
    sql_upper = sql.upper()

    if not sql_upper.startswith("SELECT"):
        return False, "Only SELECT queries allowed"

    if re.search(r"SELECT\s+\*", sql_upper):
        return False, "SELECT * not allowed — list columns explicitly"

    for kw in FORBIDDEN_KEYWORDS:
        if re.search(rf"\b{kw}\b", sql_upper):
            return False, f"Forbidden keyword: {kw}"

    if len([s for s in sql.split(";") if s.strip()]) > 1:
        return False, "Multiple SQL statements not allowed"

    if len(sql) > 10_000:
        return False, "Query too large"

    if "--" in sql or "/*" in sql or "*/" in sql:
        return False, "SQL comments not allowed"

    try:
        parsed = sqlglot.parse_one(sql, dialect="mysql")
    except Exception as e:
        return False, f"Invalid SQL syntax: {e}"

    meta = _meta_lower()
    valid_tables = set(meta.keys())

    # Build alias → real table name map
    alias_map = {}
    for t in parsed.find_all(exp.Table):
        if t.name:
            alias = (t.alias or t.name).lower()
            alias_map[alias] = t.name.lower()

    found_tables = list(set(alias_map.values()))

    for t in found_tables:
        if t not in valid_tables:
            return False, f"Table not found in schema: '{t}'"

    valid_columns: set[str] = set()
    for t in found_tables:
        if t in meta:
            valid_columns.update(c.lower() for c in meta[t]["columns"])

    numeric_cols = _numeric_cols(meta, found_tables)
    fk_pairs = _all_valid_fk_pairs(meta)

    print("\nFK PAIRS FOUND:", len(fk_pairs))
    print(fk_pairs)

    select_node = parsed.find(exp.Select)
    select_aliases: set[str] = set()

    if select_node:
        for expr in select_node.expressions:
            if isinstance(expr, exp.Alias) and expr.alias:
                select_aliases.add(expr.alias.lower())

    for col in parsed.find_all(exp.Column):
        col_name = col.name.lower()
        if not col_name or col_name == "*":
            continue
        if isinstance(col.parent, exp.Alias):
            continue
        if col_name in select_aliases:
            continue
        if _in_subquery(col):
            continue
        if col_name not in valid_columns:
            in_where = False
            anc = col.parent
            while anc is not None:
                if isinstance(anc, exp.Where):
                    in_where = True
                    break
                anc = anc.parent
                
            if in_where:
                return False, f"COLUMN_NOT_IN_DB: Column not found in schema: '{col_name}'"
            return False, f"Column not found in schema: '{col_name}'"

    for join in parsed.find_all(exp.Join):
        on_clause = join.args.get("on")
        if on_clause is None:
            continue

        eq_nodes = list(on_clause.find_all(exp.EQ))
        if not eq_nodes:
            continue

        join_is_valid = False

        for eq in eq_nodes:
            left = eq.left
            right = eq.right

            if not (isinstance(left, exp.Column) and isinstance(right, exp.Column)):
                join_is_valid = True
                break

            left_tbl = alias_map.get((left.table or "").lower(), (left.table or "").lower())
            right_tbl = alias_map.get((right.table or "").lower(), (right.table or "").lower())
            left_col = left.name.lower()
            right_col = right.name.lower()

            # Natural-key short-circuit: roll_no (and similar) join any table
            if left_col == right_col and left_col in IMPLICIT_NATURAL_KEYS:
                join_is_valid = True
                break

            if left_tbl and right_tbl:
                pair_a = (f"{left_tbl}.{left_col}", f"{right_tbl}.{right_col}")
                pair_b = (f"{right_tbl}.{right_col}", f"{left_tbl}.{left_col}")

                if pair_a in fk_pairs or pair_b in fk_pairs:
                    join_is_valid = True
                    break
            else:
                for (l, r) in fk_pairs:
                    if l.split(".")[-1] == left_col and r.split(".")[-1] == right_col:
                        join_is_valid = True
                        break
                    if l.split(".")[-1] == right_col and r.split(".")[-1] == left_col:
                        join_is_valid = True
                        break

                if join_is_valid:
                    break

        if not join_is_valid:
            joined_tbl = join.find(exp.Table)
            tname = joined_tbl.name if joined_tbl else "unknown"
            # Don't hard-reject — relationships.json is never 100% complete.
            # MySQL itself will reject truly invalid joins with a clear error.
            log.warning(
                "Join on '%s' not in FK registry — passing through to DB", tname
            )
            continue

    has_agg_kw = bool(re.search(r"\b(COUNT|SUM|AVG|MAX|MIN)\s*\(", sql_upper))
    has_group = "GROUP BY" in sql_upper
    has_order = "ORDER BY" in sql_upper
    has_distinct = "DISTINCT" in sql_upper
    has_having = "HAVING" in sql_upper
    has_limit = bool(re.search(r"\bLIMIT\b", sql_upper))

    bare_aggregate = has_agg_kw and not has_group

    if select_node and has_agg_kw:

        where_node = parsed.find(exp.Where)
        if where_node:
            for func in where_node.find_all(
                exp.Count, exp.Sum, exp.Avg, exp.Max, exp.Min, exp.Anonymous
            ):
                if _is_agg_func(func):

                    if _in_subquery(func):
                        continue

                    return False, "Aggregate function found in WHERE clause. Move to HAVING."

        # FIXED INDENTATION BLOCK (THIS WAS BROKEN)
        for func in parsed.find_all(exp.Sum, exp.Avg):

            # Allow AVG(CASE...) and SUM(CASE...)
            if func.find(exp.Case):
                continue

            for col in func.find_all(exp.Column):
                col_name = col.name.lower()

                if col_name in valid_columns and col_name not in numeric_cols:
                    return False, (
                        f"Cannot apply SUM/AVG to non-numeric column '{col_name}'."
                    )

        if has_group:
            group_node = parsed.find(exp.Group)
            group_refs: set[str] = set()

            if group_node:
                for col in group_node.find_all(exp.Column):
                    group_refs.add(col.name.lower())
                for ident in group_node.find_all(exp.Identifier):
                    group_refs.add(ident.name.lower())

            for expr in select_node.expressions:
                inner = expr.args.get("this", expr) if isinstance(expr, exp.Alias) else expr

                if _is_agg_func(inner) or _contains_agg(inner):
                    continue

                if isinstance(inner, exp.Column):
                    if inner.name.lower() not in group_refs:
                        return False, f"Column '{inner.name}' missing in GROUP BY"

    if has_having and not has_group:
        return False, "HAVING clause requires GROUP BY."

    if has_order:
        order_node = parsed.find(exp.Order)
        if order_node:
            for ordered in order_node.find_all(exp.Column):
                col_name = ordered.name.lower()
                if col_name not in valid_columns and col_name not in select_aliases:
                    return False, f"ORDER BY references invalid column '{col_name}'"

    ranking_hints = re.search(
        r"\b(top|highest|lowest|best|worst|most|least|rank)\b",
        sql,
        re.IGNORECASE
    )

    if ranking_hints and not has_limit:
        return False, "Ranking query missing LIMIT"
    if ranking_hints and not has_order:
        return False, "Ranking query missing ORDER BY"

    if not has_limit and not bare_aggregate:
        return False, "LIMIT required"
    if has_order and not has_limit:
        return False, "ORDER BY requires LIMIT"
    if has_distinct and not has_limit:
        return False, "DISTINCT requires LIMIT"
    if has_group and not has_limit:
        return False, "GROUP BY requires LIMIT"

    m = re.search(r"\bLIMIT\s+(\d+)", sql_upper)
    if m and int(m.group(1)) > MAX_ROWS_LIMIT:
        return False, f"LIMIT exceeds {MAX_ROWS_LIMIT}"

    return True, "Valid query"