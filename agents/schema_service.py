# import mysql.connector
# from threading import Lock

# # ==================================================
# # DATABASE CONFIG
# # ==================================================

# from config.database import (
#     DB_CONFIG
# )
# # ==================================================
# # CACHE
# # ==================================================

# SCHEMA_CACHE = None
# CACHE_LOCK = Lock()

# # ==================================================
# # DB CONNECTION
# # ==================================================

# def get_db():
#     return mysql.connector.connect(**DB_CONFIG)

# # ==================================================
# # LOAD COMPLETE SCHEMA ONCE
# # ==================================================

# def load_schema_metadata():

#     conn = get_db()
#     cursor = conn.cursor(dictionary=True)

#     metadata = {}

#     # ----------------------------------------
#     # GET ALL TABLES
#     # ----------------------------------------

#     cursor.execute("""
#         SELECT TABLE_NAME
#         FROM INFORMATION_SCHEMA.TABLES
#         WHERE TABLE_SCHEMA = %s
#     """, (DB_CONFIG["database"],))

#     tables = [row["TABLE_NAME"] for row in cursor.fetchall()]

#     # ----------------------------------------
#     # PROCESS EACH TABLE
#     # ----------------------------------------

#     for table in tables:

#         metadata[table] = {
#             "columns": {},
#             "primary_keys": [],
#             "foreign_keys": []
#         }

#         # ------------------------------------
#         # COLUMNS + DATA TYPES
#         # ------------------------------------

#         cursor.execute("""
#             SELECT
#                 COLUMN_NAME,
#                 DATA_TYPE
#             FROM INFORMATION_SCHEMA.COLUMNS
#             WHERE TABLE_SCHEMA = %s
#             AND TABLE_NAME = %s
#         """, (
#             DB_CONFIG["database"],
#             table
#         ))

#         for row in cursor.fetchall():

#             metadata[table]["columns"][
#                 row["COLUMN_NAME"]
#             ] = row["DATA_TYPE"]

#         # ------------------------------------
#         # PRIMARY KEYS
#         # ------------------------------------

#         cursor.execute("""
#             SELECT COLUMN_NAME
#             FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
#             WHERE TABLE_SCHEMA = %s
#             AND TABLE_NAME = %s
#             AND CONSTRAINT_NAME = 'PRIMARY'
#         """, (
#             DB_CONFIG["database"],
#             table
#         ))

#         metadata[table]["primary_keys"] = [
#             row["COLUMN_NAME"]
#             for row in cursor.fetchall()
#         ]

#         # ------------------------------------
#         # FOREIGN KEYS
#         # ------------------------------------

#         cursor.execute("""
#             SELECT
#                 COLUMN_NAME,
#                 REFERENCED_TABLE_NAME,
#                 REFERENCED_COLUMN_NAME
#             FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
#             WHERE TABLE_SCHEMA = %s
#             AND TABLE_NAME = %s
#             AND REFERENCED_TABLE_NAME IS NOT NULL
#         """, (
#             DB_CONFIG["database"],
#             table
#         ))

#         for row in cursor.fetchall():

#             metadata[table]["foreign_keys"].append(
#                 {
#                     "column": row["COLUMN_NAME"],
#                     "references_table":
#                         row["REFERENCED_TABLE_NAME"],
#                     "references_column":
#                         row["REFERENCED_COLUMN_NAME"]
#                 }
#             )

#     cursor.close()
#     conn.close()

#     return metadata

# # ==================================================
# # PUBLIC FUNCTION
# # ==================================================

# def get_database_metadata():

#     global SCHEMA_CACHE

#     if SCHEMA_CACHE is not None:
#         return SCHEMA_CACHE

#     with CACHE_LOCK:

#         if SCHEMA_CACHE is None:

#             print(
#                 "\nLoading schema metadata "
#                 "(first time only)..."
#             )

#             SCHEMA_CACHE = load_schema_metadata()

#     return SCHEMA_CACHE

# # ==================================================
# # OPTIONAL CACHE REFRESH
# # ==================================================

# def refresh_schema_cache():

#     global SCHEMA_CACHE

#     with CACHE_LOCK:

#         print("\nRefreshing schema cache...")

#         SCHEMA_CACHE = load_schema_metadata()

#     return SCHEMA_CACHE

# # ==================================================
# # TESTING
# # ==================================================

# if __name__ == "__main__":

#     metadata = get_database_metadata()

#     print("\nTotal Tables:", len(metadata))

#     for table, info in metadata.items():

#         print("\n" + "=" * 60)

#         print("TABLE:", table)

#         print("\nCOLUMNS:")

#         for col, dtype in info["columns"].items():
#             print(f"  {col} ({dtype})")

#         print("\nPRIMARY KEYS:")

#         for pk in info["primary_keys"]:
#             print(f"  {pk}")

#         print("\nFOREIGN KEYS:")

#         for fk in info["foreign_keys"]:
#             print(
#                 f"  {fk['column']} -> "
#                 f"{fk['references_table']}."
#                 f"{fk['references_column']}"
#             )


# import mysql.connector
# from threading import Lock
# from config.database import DB_CONFIG

# # =============================================
# # CACHE
# # =============================================
# SCHEMA_CACHE = None
# CACHE_LOCK = Lock()

# # =============================================
# # DB CONNECTION
# # =============================================
# def get_db():
#     return mysql.connector.connect(**DB_CONFIG)

# # =============================================
# # LOAD COMPLETE SCHEMA
# # =============================================
# def load_schema_metadata():
#     conn = get_db()
#     cursor = conn.cursor(dictionary=True)
#     metadata = {}

#     cursor.execute("""
#         SELECT TABLE_NAME
#         FROM INFORMATION_SCHEMA.TABLES
#         WHERE TABLE_SCHEMA = %s
#           AND TABLE_TYPE = 'BASE TABLE'
#     """, (DB_CONFIG["database"],))

#     # FIX: Added TABLE_TYPE = 'BASE TABLE' to exclude views
#     tables = [row["TABLE_NAME"] for row in cursor.fetchall()]

#     for table in tables:
#         metadata[table] = {
#             "columns": {},
#             "primary_keys": [],
#             "foreign_keys": []
#         }

#         cursor.execute("""
#             SELECT COLUMN_NAME, DATA_TYPE
#             FROM INFORMATION_SCHEMA.COLUMNS
#             WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
#             ORDER BY ORDINAL_POSITION
#         """, (DB_CONFIG["database"], table))

#         for row in cursor.fetchall():
#             metadata[table]["columns"][row["COLUMN_NAME"]] = row["DATA_TYPE"]

#         cursor.execute("""
#             SELECT COLUMN_NAME
#             FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
#             WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
#               AND CONSTRAINT_NAME = 'PRIMARY'
#         """, (DB_CONFIG["database"], table))

#         metadata[table]["primary_keys"] = [
#             row["COLUMN_NAME"] for row in cursor.fetchall()
#         ]

#         cursor.execute("""
#             SELECT COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME
#             FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
#             WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
#               AND REFERENCED_TABLE_NAME IS NOT NULL
#         """, (DB_CONFIG["database"], table))

#         for row in cursor.fetchall():
#             metadata[table]["foreign_keys"].append({
#                 "column": row["COLUMN_NAME"],
#                 "references_table": row["REFERENCED_TABLE_NAME"],
#                 "references_column": row["REFERENCED_COLUMN_NAME"]
#             })

#     cursor.close()
#     conn.close()
#     return metadata


# # =============================================
# # PUBLIC FUNCTION — thread-safe singleton cache
# # =============================================
# def get_database_metadata():
#     global SCHEMA_CACHE
#     if SCHEMA_CACHE is not None:
#         return SCHEMA_CACHE
#     with CACHE_LOCK:
#         if SCHEMA_CACHE is None:
#             print("\nLoading schema metadata (first time only)...")
#             SCHEMA_CACHE = load_schema_metadata()
#     return SCHEMA_CACHE


# # =============================================
# # CACHE REFRESH — call this after DB schema changes
# # =============================================
# def refresh_schema_cache():
#     global SCHEMA_CACHE
#     with CACHE_LOCK:
#         print("\nRefreshing schema cache...")
#         SCHEMA_CACHE = load_schema_metadata()
#     return SCHEMA_CACHE


# if __name__ == "__main__":
#     metadata = get_database_metadata()
#     print(f"\nTotal Tables: {len(metadata)}")
#     for table, info in metadata.items():
#         print(f"\n{'='*50}")
#         print(f"TABLE: {table}")
#         print(f"  Columns ({len(info['columns'])}): {', '.join(info['columns'].keys())}")
#         print(f"  PKs: {info['primary_keys']}")
#         print(f"  FKs: {len(info['foreign_keys'])}")


from __future__ import annotations

import logging
import re
from collections import defaultdict
from threading import Lock
from typing import Dict, List, Optional, Set
import json

import mysql.connector

from config.database import DB_CONFIG

# ======================================================================
# LOGGING
# ======================================================================

log = logging.getLogger("schema_service")

if not log.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(
        logging.Formatter("[%(name)s] %(levelname)s %(message)s")
    )
    log.addHandler(_h)

log.setLevel(logging.INFO)

# ======================================================================
# DB CONNECTION
# ======================================================================


def get_db() -> mysql.connector.MySQLConnection:
    return mysql.connector.connect(**DB_CONFIG)


# ======================================================================
# COLUMN CLASSIFICATION (UNCHANGED - STILL USEFUL)
# ======================================================================

_NUMERIC_SQL_TYPES = {
    "tinyint",
    "smallint",
    "mediumint",
    "int",
    "integer",
    "bigint",
    "float",
    "double",
    "decimal",
    "numeric",
    "real",
    "bit",
}

_DATE_SQL_TYPES = {
    "date",
    "datetime",
    "timestamp",
    "time",
    "year",
}

_TEXT_SQL_TYPES = {
    "char",
    "varchar",
    "tinytext",
    "text",
    "mediumtext",
    "longtext",
    "enum",
    "set",
    "json",
}

_STATUS_PATTERNS = re.compile(
    r"\b(status|state|type|flag|mode|stage|phase|level|tier|category|kind|class)\b",
    re.IGNORECASE,
)

_DATE_PATTERNS = re.compile(
    r"(date|time|at|on|created|updated|modified|deleted|started|ended|born|expir)",
    re.IGNORECASE,
)

_METRIC_PATTERNS = re.compile(
    r"(amount|price|cost|salary|fee|balance|total|count|qty|quantity"
    r"|score|grade|gpa|cgpa|marks|points|rate|ratio|percent|age"
    r"|revenue|profit|loss)",
    re.IGNORECASE,
)

_ID_PATTERNS = re.compile(
    r"(^id$|_id$|^id_|\bid\b)",
    re.IGNORECASE,
)


def classify_column(col_name: str, sql_type: str) -> str:
    base_type = sql_type.lower().split("(")[0].strip()

    if _ID_PATTERNS.search(col_name) and base_type in _NUMERIC_SQL_TYPES:
        return "identifier"

    if _STATUS_PATTERNS.search(col_name):
        return "status"

    if base_type in _NUMERIC_SQL_TYPES or _METRIC_PATTERNS.search(col_name):
        return "numeric"

    if base_type in _DATE_SQL_TYPES or _DATE_PATTERNS.search(col_name):
        return "date"

    return "text"


# ======================================================================
# SCHEMA GRAPH
# ======================================================================


class SchemaGraph:
    def __init__(self) -> None:
        self._adj: Dict[str, Dict[str, dict]] = defaultdict(dict)

    def add_edge(
        self,
        a: str,
        b: str,
        via: str,
        edge_type: str = "explicit",
    ):
        weight = 1.0 if edge_type == "explicit" else 0.5

        for s, d in ((a, b), (b, a)):
            existing = self._adj[s].get(d, {})

            if existing.get("weight", 0) < weight:
                self._adj[s][d] = {
                    "via": via,
                    "type": edge_type,
                    "weight": weight,
                }

    def neighbours(self, table: str) -> Set[str]:
        return set(self._adj.get(table, {}).keys())

    def edge(self, a: str, b: str) -> Optional[dict]:
        return self._adj.get(a, {}).get(b)

    def all_edges(self):
        seen = set()
        result = []

        for a, nbrs in self._adj.items():
            for b, info in nbrs.items():
                key = tuple(sorted([a, b]))

                if key not in seen:
                    seen.add(key)
                    result.append((a, b, info))

        return result


# ======================================================================
# LOAD SCHEMA
# ======================================================================


def load_manual_relationships():

    try:
        with open(
            "metadata/relationships.json",
            "r",
            encoding="utf-8",
        ) as f:
            return json.load(f)["relationships"]

    except Exception as e:
        log.warning(f"relationships.json load failed: {e}")
        return []


def _load_schema_metadata() -> Dict:

    # 1. Load the rich metadata JSON
    import os
    json_path = "schemas/schema_metadata.json"
    rich_meta = {}
    if os.path.exists(json_path):
        with open(json_path, "r", encoding="utf-8") as f:
            rich_meta = json.load(f)

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # 2. Get all tables AND views
    cur.execute(
        """
        SELECT TABLE_NAME
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_SCHEMA = %s
    """,
        (DB_CONFIG["database"],),
    )

    tables = [r["TABLE_NAME"] for r in cur.fetchall()]

    metadata = {}
    manual_relationships = load_manual_relationships()

    for table in tables:
        if table not in rich_meta:
            # Table not in metadata — still include it with live columns only
            rich_meta[table] = {
                "description": f"Table: {table}",
                "questions_answered": [],
                "join_paths": "",
                "is_preferred_view": False,
                "sensitive_columns": []
            }

        table_rich = rich_meta[table]
        sensitive_cols = set(table_rich.get("sensitive_columns", []))

        metadata[table] = {
            "columns": {},
            "column_descriptions": {},
            "primary_keys": [],
            "foreign_keys": [],
            "description": table_rich.get("description", ""),
            "questions_answered": table_rich.get("questions_answered", []),
            "join_paths": table_rich.get("join_paths", ""),
            "is_preferred_view": table_rich.get("is_preferred_view", False)
        }

        if "use_instead_of" in table_rich:
            metadata[table]["use_instead_of"] = table_rich["use_instead_of"]

        # ==========================================================
        # COLUMNS
        # ==========================================================

        cur.execute(
            """
            SELECT COLUMN_NAME, DATA_TYPE
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = %s
              AND TABLE_NAME = %s
        """,
            (DB_CONFIG["database"], table),
        )

        for r in cur.fetchall():
            col_name = r["COLUMN_NAME"]
            # STRIP SENSITIVE COLUMNS
            if col_name in sensitive_cols:
                continue

            metadata[table]["columns"][col_name] = r["DATA_TYPE"]
            
            # Add description if available
            if col_name in table_rich.get("columns", {}):
                metadata[table]["column_descriptions"][col_name] = table_rich["columns"][col_name]

        # ==========================================================
        # PRIMARY KEYS
        # ==========================================================

        cur.execute(
            """
            SELECT COLUMN_NAME
            FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
            WHERE TABLE_SCHEMA = %s
              AND TABLE_NAME = %s
              AND CONSTRAINT_NAME = 'PRIMARY'
        """,
            (DB_CONFIG["database"], table),
        )

        for r in cur.fetchall():
            col_name = r["COLUMN_NAME"]
            if col_name not in sensitive_cols:
                metadata[table]["primary_keys"].append(col_name)

        # ==========================================================
        # FOREIGN KEYS
        # ==========================================================

        cur.execute(
            """
            SELECT
                COLUMN_NAME,
                REFERENCED_TABLE_NAME,
                REFERENCED_COLUMN_NAME
            FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
            WHERE TABLE_SCHEMA = %s
              AND TABLE_NAME = %s
              AND REFERENCED_TABLE_NAME IS NOT NULL
        """,
            (DB_CONFIG["database"], table),
        )

        fk_rows = cur.fetchall()

        if fk_rows:
            for r in fk_rows:
                col_name = r["COLUMN_NAME"]
                ref_col = r["REFERENCED_COLUMN_NAME"]
                # Do not add FK if column is sensitive
                if col_name in sensitive_cols:
                    continue
                
                metadata[table]["foreign_keys"].append(
                    {
                        "column": col_name,
                        "references_table": r["REFERENCED_TABLE_NAME"],
                        "references_column": ref_col,
                    }
                )
        else:
            for rel in manual_relationships:
                if rel["table"] == table:
                    if rel["column"] in sensitive_cols:
                        continue
                    metadata[table]["foreign_keys"].append(
                        {
                            "column": rel["column"],
                            "references_table": rel["references_table"],
                            "references_column": rel["references_column"],
                        }
                    )

    cur.close()
    conn.close()

    return metadata


# ======================================================================
# GRAPH BUILD
# ======================================================================


def _build_graph(metadata: Dict) -> SchemaGraph:

    g = SchemaGraph()

    for t, info in metadata.items():

        for fk in info["foreign_keys"]:

            if fk["references_table"]:

                g.add_edge(
                    t,
                    fk["references_table"],
                    fk["column"],
                    "explicit",
                )

    return g


# ======================================================================
# CACHE
# ======================================================================

_SCHEMA_CACHE = None
_GRAPH_CACHE = None
_LOCK = Lock()


def get_database_metadata():

    global _SCHEMA_CACHE

    if _SCHEMA_CACHE:
        return _SCHEMA_CACHE

    with _LOCK:

        if _SCHEMA_CACHE is None:
            log.info("Loading schema metadata")
            _SCHEMA_CACHE = _load_schema_metadata()

    return _SCHEMA_CACHE


def get_schema_graph():

    global _GRAPH_CACHE

    if _GRAPH_CACHE:
        return _GRAPH_CACHE

    with _LOCK:

        if _GRAPH_CACHE is None:
            log.info("Building schema graph")
            _GRAPH_CACHE = _build_graph(get_database_metadata())

    return _GRAPH_CACHE


# ======================================================================
# INTELLIGENCE INTEGRATION (REMOVED)
# ======================================================================

# Schema intelligence was removed in the v2 upgrade.


# ======================================================================
# NEW HELPER (IMPORTANT FOR SQL + RETRIEVER)
# ======================================================================


def get_table_neighbours(table: str) -> List[str]:
    """
    Used by:
    - schema_intelligence
    - SQL join planner
    - retriever
    """

    return list(get_schema_graph().neighbours(table))


# ======================================================================
# SIMPLE HELPERS
# ======================================================================


def list_tables() -> List[str]:
    return list(get_database_metadata().keys())


# ======================================================================
# MAIN
# ======================================================================

if __name__ == "__main__":

    metadata = get_database_metadata()

    for table, info in metadata.items():

        print("\n" + "=" * 60)
        print("TABLE:", table)

        print("FOREIGN KEYS:")
        print(info["foreign_keys"])