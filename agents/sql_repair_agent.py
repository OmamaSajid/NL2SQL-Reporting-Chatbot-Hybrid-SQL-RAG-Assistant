import os
import json
import re
import time
import logging

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate

load_dotenv()

log = logging.getLogger("sql_repair")
if not log.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s %(message)s"))
    log.addHandler(h)

log.setLevel(logging.INFO)

# =========================================================
# LLM
# =========================================================

llm = ChatGroq(
    model="openai/gpt-oss-120b",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0,
    max_retries=2,
    request_timeout=30,
)

MAX_ROWS = 500

# =========================================================
# ERROR CLASSIFICATION
# =========================================================

def _classify_error(error: str) -> str:
    e = error.lower()

    if "select *" in e:
        return "SELECT_STAR"
    if "limit" in e and "exceed" in e:
        return "LIMIT_EXCEEDED"
    if "limit" in e:
        return "LIMIT_MISSING"
    if "table not found" in e:
        return "INVALID_TABLE"
    if "column not found" in e:
        return "INVALID_COLUMN"
    if "invalid join" in e:
        return "INVALID_JOIN"
    if "group by" in e and "missing" in e:
        return "MISSING_GROUP_BY"
    if "having" in e and "group by" in e:
        return "HAVING_NO_GROUP"
    if "non-numeric" in e:
        return "AGG_NON_NUMERIC"
    if "order by" in e:
        return "ORDER_BY_ISSUE"

    return "GENERIC"


# =========================================================
# SCHEMA CONTEXT (compact)
# =========================================================

def _build_repair_context(schema: dict) -> str:
    lines = []

    for tname, tinfo in schema.items():
        cols = tinfo.get("columns", {})
        fks = tinfo.get("foreign_keys", [])

        lines.append(f"TABLE {tname}")
        lines.append("COLUMNS: " + ", ".join(cols.keys()))

        if fks:
            fk_str = ", ".join(
                f"{fk['column']}->{fk['references_table']}.{fk.get('references_column','id')}"
                for fk in fks
                if fk.get("column") and fk.get("references_table")
            )
            lines.append("FK: " + fk_str)

        lines.append("")

    return "\n".join(lines)


_SYSTEM = """
You are a MySQL SQL PATCH ENGINE.

Your job is to repair a broken SQL query.

STRICT RULES:

1. Fix ONLY the specific error provided.
2. Keep the original SQL as unchanged as possible.
3. Do NOT redesign the query.
4. Do NOT optimize the query.
5. Do NOT change business logic.
6. Only return SELECT statements.
7. Never generate INSERT, UPDATE, DELETE, DROP, ALTER, CREATE.
8. Use ONLY tables and columns that exist in the provided schema.
9. If a column is invalid, replace only that column.
10. If a table is invalid, replace only that table.
11. If LIMIT is missing, append LIMIT 500.
12. If LIMIT exceeds 500, change it to LIMIT 500.
13. If GROUP BY is missing, add only the required GROUP BY columns.
14. If ORDER BY is invalid, repair only the ORDER BY expression.
15. Never invent columns.
16. Never invent tables.
17. Never use SELECT *.
18. If the query cannot be repaired safely, return ERROR.

CRITICAL RULE — INVALID_COLUMN errors:
- If the error is "Column not found in schema: 'X'" where X is used in a WHERE filter clause
- Do NOT remove the filter and return all rows — this returns wrong/misleading data
- Instead return exactly: {{"sql": "ERROR_COLUMN_MISSING", "confidence": 0.0}}
- The system will handle this with a proper user message
- NEVER return a query that ignores the user's filter condition

OUTPUT RULES:

Return ONLY valid JSON.

Valid example:

{{"sql":"SELECT id,name FROM departments LIMIT 500","confidence":0.95}}

Failure example:

{{"sql":"ERROR","confidence":0.0}}

ABSOLUTELY FORBIDDEN:

- Markdown
- Explanations
- Notes
- Code fences
- SQL comments
- Any text before JSON
- Any text after JSON

The entire response must be a single JSON object.
"""
_prompt = ChatPromptTemplate.from_messages([
    ("system", _SYSTEM),
    ("human",
     """
Question:
{question}

Failed SQL:
{sql}

Error:
{error}

Schema:
{schema}
""")
])

_chain = _prompt | llm


# =========================================================
# HELPERS
# =========================================================

def _clean(raw: str) -> str:
    return raw.strip().replace("```json", "").replace("```", "").strip()


def _extract_json(raw: str):
    m = re.search(r"\{.*\}", raw, re.DOTALL)

    if not m:
        raise ValueError("No JSON found")

    return json.loads(m.group(0))


def _invoke(inputs: dict):
    for i in range(3):
        try:
            return _chain.invoke(inputs)
        except Exception as e:
            if "429" in str(e) or "rate" in str(e).lower():
                time.sleep(2 ** i)
            else:
                raise
    raise RuntimeError("Repair LLM failed")


# =========================================================
# QUICK PATCH
# =========================================================

def _quick_fix(sql: str, error: str):
    e = error.lower()

    if "limit" in e and "missing" in e:
        return sql.rstrip(";") + f" LIMIT {MAX_ROWS}"

    if "limit" in e and "exceed" in e:
        return re.sub(r"LIMIT\s+\d+", f"LIMIT {MAX_ROWS}", sql, flags=re.I)

    return None


# =========================================================
# MAIN REPAIR FUNCTION
# =========================================================

def repair_sql(question: str, failed_sql: str, error: str, schema: dict):
    try:
        if failed_sql == "ERROR":
            return {"sql": "ERROR", "confidence": 0.0}

        category = _classify_error(error)
        log.info(f"[repair] category={category} error={error}")

        if category == "INVALID_JOIN":
            return {"sql": "ERROR", "confidence": 0.0}

        # quick fix
        quick = _quick_fix(failed_sql, error)
        if quick:
            return {"sql": quick, "confidence": 0.95}

        # LLM repair
        response = _invoke({
            "question": question,
            "sql": failed_sql,
            "error": error,
            "schema": _build_repair_context(schema),
        })

        raw = _clean(response.content)
        log.info(f"Repair response: {raw[:300]}")

        result = _extract_json(raw)

        sql = result.get("sql", "ERROR")
        conf = float(result.get("confidence", 0.0))

        return {"sql": sql, "confidence": conf}

    except Exception as e:
        log.error(f"repair failed: {e}")
        return {"sql": "ERROR", "confidence": 0.0}