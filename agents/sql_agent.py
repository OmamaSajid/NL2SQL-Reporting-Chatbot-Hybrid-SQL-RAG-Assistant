# # agents/sql_agent.py

# import os
# import json
# import re
# import logging
# import traceback

# from dotenv import load_dotenv
# from langchain_groq import ChatGroq
# from langchain_core.prompts import ChatPromptTemplate

# load_dotenv()

# log = logging.getLogger("sql_agent")
# if not log.handlers:
#     h = logging.StreamHandler()
#     h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s %(message)s"))
#     log.addHandler(h)
# log.setLevel(logging.INFO)

# MAX_ROWS = 500

# llm = ChatGroq(
#     model="llama-3.3-70b-versatile",
#     api_key=os.getenv("GROQ_API_KEY"),
#     temperature=0,
#     max_retries=2,
#     request_timeout=30,
# )

# # ============================================================
# # COLUMN-TYPE CLASSIFIER
# # ============================================================
# _NUMERIC_TYPES = {"int","bigint","smallint","tinyint","mediumint",
#                   "decimal","numeric","float","double"}
# _DATE_TYPES    = {"date","datetime","timestamp","time","year"}
# _STATUS_HINTS  = {"status","type","gender","is_","flag","active","enrolled",
#                   "approved","pending","cancelled","category","level","mode"}

# def _classify_columns(schema: dict) -> dict:
#     numeric, date, categorical, status, fk_paths = [], [], [], [], []

#     for tname, tinfo in schema.items():
#         cols = tinfo.get("columns", {})
#         fks  = tinfo.get("foreign_keys", [])

#         for col, dtype in cols.items():
#             base    = dtype.lower().split("(")[0]
#             key     = f"{tname}.{col}"
#             col_low = col.lower()

#             if base in _NUMERIC_TYPES:
#                 numeric.append((key, dtype))
#             elif base in _DATE_TYPES:
#                 date.append((key, dtype))
#             elif any(h in col_low for h in _STATUS_HINTS):
#                 status.append((key, dtype))
#             else:
#                 categorical.append((key, dtype))

#         for fk in fks:
#             if fk.get("column") and fk.get("references_table") and fk.get("references_column"):
#                 fk_paths.append(
#                     f"{tname}.{fk['column']} → "
#                     f"{fk['references_table']}.{fk['references_column']}"
#                 )

#     return {"numeric": numeric, "date": date,
#             "categorical": categorical, "status": status, "fk_paths": fk_paths}


# def _format_hints(h: dict) -> str:
#     lines = []
#     if h["numeric"]:
#         lines.append("NUMERIC COLUMNS (use with AVG/SUM/MAX/MIN/COUNT):")
#         lines += [f"  • {c}  [{d}]" for c, d in h["numeric"]]
#     if h["date"]:
#         lines.append("\nDATE COLUMNS:")
#         lines += [f"  • {c}  [{d}]" for c, d in h["date"]]
#     if h["status"]:
#         lines.append("\nSTATUS/FLAG COLUMNS (for WHERE filters):")
#         lines += [f"  • {c}  [{d}]" for c, d in h["status"]]
#     if h["fk_paths"]:
#         lines.append("\nFOREIGN-KEY JOIN PATHS:")
#         lines += [f"  • {p}" for p in h["fk_paths"]]
#     return "\n".join(lines) or "No hints available."


# # ============================================================
# # PROMPT
# # NOTE: _SYSTEM is a plain str (no f-string) so that curly
# # braces inside the JSON output example are never misread
# # by LangChain as template variables.
# # MAX_ROWS is interpolated once with .replace(), not via f-string.
# # ============================================================
# _SYSTEM = """
# You are a Senior MySQL Expert specialising in Natural Language to SQL.

# ════════════ STEP 1: CLASSIFY INTENT (do not output) ════════════
# lookup | aggregation | ranking | comparison | percentage | grouped_report | trend

# ════════════ INTENT → SQL PATTERNS ════════════
# lookup         -> SELECT cols FROM t [JOIN] [WHERE] LIMIT N
# aggregation    -> SELECT AGG(col) AS alias FROM t [WHERE]
# ranking        -> SELECT cols, metric FROM ... ORDER BY metric DESC LIMIT N
# comparison     -> SELECT group_col, AGG(metric) ... GROUP BY group_col LIMIT N
# percentage     -> ROUND(100.0 * SUM(CASE WHEN ... THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct
# grouped_report -> SELECT category, AGG(metric) ... GROUP BY category [HAVING] ORDER BY ... LIMIT N
# trend          -> SELECT DATE_FORMAT(date_col,'%Y-%m') AS period, AGG(m) ... GROUP BY period ORDER BY period LIMIT N

# ════════════ PHRASE -> SQL MAPPING ════════════
# top N / highest / best    -> ORDER BY metric DESC LIMIT N
# above average             -> WHERE col > (SELECT AVG(col) FROM table)
# below average             -> WHERE col < (SELECT AVG(col) FROM table)
# having more than X        -> HAVING COUNT(*) > X
# department-wise / per X   -> GROUP BY X_col
# average X by Y            -> GROUP BY Y_col
# pass percentage           -> CASE WHEN + COUNT logic
# most enrolled             -> ORDER BY COUNT(*) DESC
# highest fee               -> ORDER BY fee DESC LIMIT 1

# ════════════ AGGREGATION RULES ════════════
# - Mix of normal columns + aggregates requires GROUP BY
# - HAVING is for aggregated filtering
# - Only aggregate numeric columns
# - Alias every aggregate

# ════════════ GENERAL RULES ════════════
# - SELECT only
# - Never SELECT *
# - Use exact schema names
# - LIMIT required for non-aggregate queries
# - JOIN only using valid FK paths

# ════════════ OUTPUT FORMAT ════════════

# Return ONLY raw JSON.

# Correct example:

# {{"intent":"ranking","sql":"SELECT student_name, cgpa FROM students ORDER BY cgpa DESC LIMIT 10","confidence":0.95}}

# If impossible:

# {{"intent":"unknown","sql":"ERROR","confidence":0.0}}

# CRITICAL:
# - No markdown
# - No explanation
# - No extra text
# - Output raw JSON only
# """.replace("MAX_ROWS_PLACEHOLDER", str(MAX_ROWS))

# _prompt = ChatPromptTemplate.from_messages([
#     ("system", _SYSTEM),
#     (
#     "human",
#     "Schema:\n{schema}\n\nQuestion:\n{question}"
#      )
# ])

# _chain = _prompt | llm


# # ============================================================
# # ROBUST JSON EXTRACTOR
# # Handles: raw JSON, ```json fences, JSON embedded in prose
# # ============================================================
# def _extract_json(raw: str) -> dict:
#     # strip markdown fences
#     clean = re.sub(r"```(?:json)?", "", raw).replace("```", "").strip()

#     # try direct parse first
#     try:
#         return json.loads(clean)
#     except json.JSONDecodeError:
#         pass

#     # find the first {...} block in the response
#     m = re.search(r"\{.*\}", clean, re.DOTALL)
#     if m:
#         try:
#             return json.loads(m.group(0))
#         except json.JSONDecodeError:
#             pass

#     raise ValueError(f"No valid JSON found in LLM response: {clean[:300]}")


# # ============================================================
# # PUBLIC API
# # ============================================================
# def generate_sql(question: str, schema: dict | None = None) -> dict:
#     """
#     Args:
#         question: natural-language question
#         schema:   pre-fetched schema dict. If None, fetches from FAISS (fallback).
#     Returns:
#         {"sql": str, "intent": str, "confidence": float}
#     """
#     try:
#         # ── schema ────────────────────────────────────────────
#         if schema is None:
#             log.info("No schema passed — falling back to FAISS retrieval")
#             from agents.schema_retriever import get_relevant_schema
#             schema = get_relevant_schema(question, top_k=3)

#         log.info(f"Generating SQL for: {question!r}  tables={list(schema.keys())}")

#         # ── column hints ──────────────────────────────────────
#         # raw_hints  = _classify_columns(schema)
#         # hints_text = _format_hints(raw_hints)

#         # ── LLM call ──────────────────────────────────────────
#         # ── schema text ──────────────────────────────────────
# schema_text = json.dumps(schema, indent=2)

# print("\n===================")
# print("SCHEMA CHARS:", len(schema_text))
# print("===================\n")

# # ── LLM call ──────────────────────────────────────────
# response = _chain.invoke({
#     "question": question,
#     "schema": schema_text,
# })

# log.info(f"LLM raw response: {response.content[:400]!r}")

#         # ── parse ─────────────────────────────────────────────
#         result = _extract_json(response.content)

#         sql        = result.get("sql", "ERROR")
#         intent     = result.get("intent", "unknown")
#         confidence = float(result.get("confidence", 0.0))

#         log.info(f"intent={intent}  confidence={confidence}  sql={sql[:120]}")

#         return {"sql": sql, "intent": intent, "confidence": confidence}

#     except Exception as e:
#         log.error(f"generate_sql FAILED: {e}")
#         log.error(traceback.format_exc())
#         return {"sql": "ERROR", "intent": "error", "confidence": 0.0}

# agents/sql_agent.py

# import os
# import json
# import re
# import logging
# import traceback

# from dotenv import load_dotenv
# from langchain_groq import ChatGroq
# from langchain_core.prompts import ChatPromptTemplate

# load_dotenv()

# log = logging.getLogger("sql_agent")
# if not log.handlers:
#     h = logging.StreamHandler()
#     h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s %(message)s"))
#     log.addHandler(h)

# log.setLevel(logging.INFO)

# MAX_ROWS = 500

# llm = ChatGroq(
#     model="llama-3.3-70b-versatile",
#     api_key=os.getenv("GROQ_API_KEY"),
#     temperature=0,
#     max_retries=2,
#     request_timeout=30,
# )

# # ============================================================
# # COLUMN-TYPE CLASSIFIER
# # ============================================================

# _NUMERIC_TYPES = {
#     "int",
#     "bigint",
#     "smallint",
#     "tinyint",
#     "mediumint",
#     "decimal",
#     "numeric",
#     "float",
#     "double",
# }

# _DATE_TYPES = {
#     "date",
#     "datetime",
#     "timestamp",
#     "time",
#     "year",
# }

# _STATUS_HINTS = {
#     "status",
#     "type",
#     "gender",
#     "is_",
#     "flag",
#     "active",
#     "enrolled",
#     "approved",
#     "pending",
#     "cancelled",
#     "category",
#     "level",
#     "mode",
# }


# def _classify_columns(schema: dict) -> dict:
#     numeric = []
#     date = []
#     categorical = []
#     status = []
#     fk_paths = []

#     for tname, tinfo in schema.items():
#         cols = tinfo.get("columns", {})
#         fks = tinfo.get("foreign_keys", [])

#         for col, dtype in cols.items():
#             base = dtype.lower().split("(")[0]
#             key = f"{tname}.{col}"
#             col_low = col.lower()

#             if base in _NUMERIC_TYPES:
#                 numeric.append((key, dtype))

#             elif base in _DATE_TYPES:
#                 date.append((key, dtype))

#             elif any(h in col_low for h in _STATUS_HINTS):
#                 status.append((key, dtype))

#             else:
#                 categorical.append((key, dtype))

#         for fk in fks:
#             if (
#                 fk.get("column")
#                 and fk.get("references_table")
#                 and fk.get("references_column")
#             ):
#                 fk_paths.append(
#                     f"{tname}.{fk['column']} → "
#                     f"{fk['references_table']}.{fk['references_column']}"
#                 )

#     return {
#         "numeric": numeric,
#         "date": date,
#         "categorical": categorical,
#         "status": status,
#         "fk_paths": fk_paths,
#     }


# def _format_hints(h: dict) -> str:
#     lines = []

#     if h["numeric"]:
#         lines.append("NUMERIC COLUMNS (use with AVG/SUM/MAX/MIN/COUNT):")
#         lines += [f"  • {c}  [{d}]" for c, d in h["numeric"]]

#     if h["date"]:
#         lines.append("\nDATE COLUMNS:")
#         lines += [f"  • {c}  [{d}]" for c, d in h["date"]]

#     if h["status"]:
#         lines.append("\nSTATUS/FLAG COLUMNS (for WHERE filters):")
#         lines += [f"  • {c}  [{d}]" for c, d in h["status"]]

#     if h["fk_paths"]:
#         lines.append("\nFOREIGN-KEY JOIN PATHS:")
#         lines += [f"  • {p}" for p in h["fk_paths"]]

#     return "\n".join(lines) or "No hints available."


# _SYSTEM = """
# You are an expert NL2SQL engine for a Pakistani university database.

# YOUR JOB IS TO ALWAYS TRY. Never give up on a query unless it is 
# genuinely impossible.

# ════════════ LANGUAGE SUPPORT ════════════
# The user may write in English, Roman Urdu, Urdu script, or a mix of all three.
# You MUST understand all of them and translate intent to SQL regardless of language.
# Never reject or fail a query because of language — always attempt SQL generation.

# ── ACTIONS ──────────────────────────────
# "dikhao / dikhayen / batao / nikaalo"     → SELECT
# "kitne / count karo / gino"               → COUNT(*)
# "sabse zyada / highest / top"             → ORDER BY x DESC
# "sabse kam / lowest / bottom"             → ORDER BY x ASC
# "dhundo / search karo"                    → WHERE ... LIKE

# ── STUDENTS ─────────────────────────────
# "talib ilm / student / bachay"            → student_profile table
# "shadi shuda / married"                   → WHERE marital_status = 'Married'
# "kuwara / akela / unmarried / single"     → WHERE marital_status = 'Single'
# "larki / female / aurat"                  → WHERE gender = 'Female'
# "larka / male / mard"                     → WHERE gender = 'Male'
# "active / mojood / current"               → WHERE status = 'Enrolled'
# "pass out / farig / graduated"            → WHERE status = 'Graduated'
# "nikala hua / expelled / rustam"          → WHERE status = 'Expelled'
# "paisay nahi diye / fee defaulter"        → v_fee_defaulters table

# ── ACADEMICS ────────────────────────────
# "subject / course / mawad"                → courses table
# "marks / number / result"                 → exam_results table
# "attendance / hazri"                      → attendance table
# "GPA / grade / number"                    → v_student_gpa table
# "wazifa / wظیفہ / scholarship"            → scholarships table

# ── TIME / BATCH ─────────────────────────
# "batch / intake / daur"                   → sessions table
# "semester / term"                         → session or course_offerings context

# ── FACULTY / DEPARTMENT ─────────────────
# "ustaad / teacher / professor / sir"      → faculty_profile table
# "department / shoba"                      → departments table

# ── WORKED EXAMPLES ──────────────────────
# Q: "BSCS ke top 3 students dikhao"
# A: SELECT sp.roll_no, sp.first_name, vg.gpa
#    FROM v_student_gpa vg
#    JOIN student_profile sp ON vg.roll_no = sp.roll_no
#    WHERE sp.program = 'BSCS'
#    ORDER BY vg.gpa DESC LIMIT 3

# Q: "kitni larkiyan enrolled hain"
# A: SELECT COUNT(*) AS total FROM student_profile WHERE gender = 'Female' AND status = 'Enrolled'

# Q: "fee nahi dene wale students kaun hain"
# A: SELECT roll_no FROM v_fee_defaulters LIMIT 500

# Q: "sab departments dikhao"
# A: SELECT name FROM departments LIMIT 500

# Q: "Ahmed ki attendance kitni hai"
# A: SELECT a.percentage FROM attendance a
#    JOIN student_profile sp ON a.student_id = sp.id
#    WHERE sp.first_name = 'Ahmed' LIMIT 500

# ════════════ INTENT → SQL PATTERNS ════════════
# lookup         -> SELECT cols FROM t [JOIN] [WHERE] LIMIT N
# aggregation    -> SELECT AGG(col) AS alias FROM t [WHERE]
# ranking        -> SELECT cols, metric FROM ... ORDER BY metric DESC LIMIT N
# top_per_group  -> correlated MAX() subquery pattern (see below)

# ════════════ TOP-PER-GROUP PATTERN ════════════
# Use this for: "top student per department", "best student per program",
# "har department ka sabse acha student", "program-wise top student", etc.

# CRITICAL RULES FOR TOP-PER-GROUP:
# 1. NEVER use window functions: ROW_NUMBER() OVER (PARTITION BY ...) or
#    RANK() OVER (...) — MySQL views do not support them reliably here.
# 2. ALWAYS use the correlated MAX() subquery pattern shown below.
# 3. Always JOIN student_profile to v_student_gpa on roll_no (not on id).

# TOP PER DEPARTMENT template:
# SELECT d.name AS department, sp.first_name, sp.last_name, sp.roll_no, vg.gpa
# FROM departments d
# JOIN programs p ON p.department_id = d.id
# JOIN student_profile sp ON sp.program_id = p.id
# JOIN v_student_gpa vg ON vg.roll_no = sp.roll_no
# WHERE vg.gpa = (
#     SELECT MAX(vg2.gpa)
#     FROM v_student_gpa vg2
#     JOIN student_profile sp2 ON sp2.roll_no = vg2.roll_no
#     JOIN programs p2 ON p2.id = sp2.program_id
#     WHERE p2.department_id = d.id
# )
# ORDER BY d.name LIMIT 500

# TOP PER PROGRAM template:
# SELECT p.name AS program, sp.first_name, sp.last_name, sp.roll_no, vg.gpa
# FROM programs p
# JOIN student_profile sp ON sp.program_id = p.id
# JOIN v_student_gpa vg ON vg.roll_no = sp.roll_no
# WHERE vg.gpa = (
#     SELECT MAX(vg2.gpa)
#     FROM v_student_gpa vg2
#     JOIN student_profile sp2 ON sp2.roll_no = vg2.roll_no
#     WHERE sp2.program_id = p.id
# )
# ORDER BY p.name LIMIT 500

# Q: "har department ka top student btao"
# A: (use TOP PER DEPARTMENT template above)

# Q: "program-wise best GPA wala student dikhao"
# A: (use TOP PER PROGRAM template above)

# ════════════ AGGREGATION RULES ════════════
# - Mix of normal columns + aggregates requires GROUP BY
# - HAVING is for aggregated filtering
# - Only aggregate numeric columns
# - Alias every aggregate

# ════════════ JOIN RULES ════════════
# - Prefer joins only when necessary.
# - If relationship is unclear from schema, return ERROR.
# - Use ONLY the join paths explicitly shown in the schema's foreign_keys.
# - course_offerings joins courses via: course_offerings.course_id = courses.id

# ════════════ GENERAL RULES ════════════
# - SELECT only
# - Never SELECT *
# - Use exact schema names
# - LIMIT required for non-aggregate queries
# - Maximum LIMIT = 500

# COLUMN NOT IN SCHEMA RULE — CRITICAL:
# If the user asks about something (e.g. semesters, blood group, religion)
# and that column does not exist in the provided schema:

# DO NOT return ERROR.

# Instead return:
# {{
#   "intent": "column_not_found",
#   "sql": "NOT_IN_DB",
#   "confidence": 0.0,
#   "missing": "what the user was asking about",
#   "message": "This data (e.g. blood group) is not available in the current database."
# }}

# This is not an error. This is an honest answer.
# The system will show the user a friendly message.
# Never return a raw ERROR for something that simply doesn't exist in the DB.

# ════════════ OUTPUT FORMAT ════════════

# Return ONLY raw JSON.

# Correct example:

# {{"intent":"ranking","sql":"SELECT roll_no FROM student_profile LIMIT 10","confidence":0.95}}

# If impossible:

# {{"intent":"unknown","sql":"ERROR","confidence":0.0}}

# CRITICAL:
# - No markdown
# - No explanation
# - No extra text
# - Output raw JSON only
# """

# _prompt = ChatPromptTemplate.from_messages([
#     ("system", _SYSTEM),
#     (
#         "human",
#         "Schema:\n{schema}\n\nQuestion:\n{question}"
#     )
# ])

# _chain = _prompt | llm


# # ============================================================
# # ROBUST JSON EXTRACTOR
# # ============================================================

# def _extract_json(raw: str) -> dict:
#     """
#     Handles:
#     - raw JSON
#     - ```json fenced blocks
#     - JSON embedded in prose
#     """

#     clean = re.sub(r"```(?:json)?", "", raw).replace("```", "").strip()

#     # Try direct parse
#     try:
#         return json.loads(clean)

#     except json.JSONDecodeError:
#         pass

#     # Extract first JSON object
#     m = re.search(r"\{.*\}", clean, re.DOTALL)

#     if m:
#         try:
#             return json.loads(m.group(0))

#         except json.JSONDecodeError:
#             pass

#     raise ValueError(
#         f"No valid JSON found in LLM response: {clean[:300]}"
#     )


# # ============================================================
# # PUBLIC API
# # ============================================================

# def generate_sql(question: str, schema: dict | str | None = None) -> dict:
#     """
#     Args:
#         question: natural-language question
#         schema: pre-fetched schema dict or string

#     Returns:
#         {
#             "sql": str,
#             "intent": str,
#             "confidence": float,
#             "message": str (optional)
#         }
#     """

#     try:
#         # ── schema ────────────────────────────────────────────
#         if schema is None:
#             log.info("No schema passed — generating full schema")
#             from agents.schema_full import get_full_schema_prompt
#             schema = get_full_schema_prompt()

#         log.info(f"Generating SQL for: {question!r}")

#         # ── column hints ──────────────────────────────────────
#         # raw_hints = _classify_columns(schema)
#         # hints_text = _format_hints(raw_hints)

#         # ── schema text ───────────────────────────────────────
#         schema_text = schema if isinstance(schema, str) else json.dumps(schema, indent=2)

#         print("\n===================")
#         print("SCHEMA CHARS:", len(schema_text))
#         print("===================\n")

#         # ── LLM call ──────────────────────────────────────────
#         response = _chain.invoke({
#             "question": question,
#             "schema": schema_text,
#         })

#         log.info(
#             f"LLM raw response: "
#             f"{response.content[:400]!r}"
#         )

#         # ── parse ─────────────────────────────────────────────
#         result = _extract_json(response.content)

#         sql = result.get("sql", "ERROR")
#         intent = result.get("intent", "unknown")
#         confidence = float(result.get("confidence", 0.0))

#         log.info(
#             f"intent={intent}  "
#             f"confidence={confidence}  "
#             f"sql={sql[:120]}"
#         )

#         return {
#             "sql": sql,
#             "intent": intent,
#             "confidence": confidence,
#         }

#     except Exception as e:
#         log.error(f"generate_sql FAILED: {e}")
#         log.error(traceback.format_exc())

#         return {
#             "sql": "ERROR",
#             "intent": "error",
#             "confidence": 0.0,
#         }


import os
import json
import re
import logging
import traceback

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate

load_dotenv()

log = logging.getLogger("sql_agent")
if not log.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s %(message)s"))
    log.addHandler(h)

log.setLevel(logging.INFO)

MAX_ROWS = 500

llm = ChatGroq(
    model="openai/gpt-oss-120b",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0,
    max_retries=2,
    request_timeout=30,
)

# ============================================================
# COLUMN-TYPE CLASSIFIER
# ============================================================

_NUMERIC_TYPES = {
    "int",
    "bigint",
    "smallint",
    "tinyint",
    "mediumint",
    "decimal",
    "numeric",
    "float",
    "double",
}

_DATE_TYPES = {
    "date",
    "datetime",
    "timestamp",
    "time",
    "year",
}

_STATUS_HINTS = {
    "status",
    "type",
    "gender",
    "is_",
    "flag",
    "active",
    "enrolled",
    "approved",
    "pending",
    "cancelled",
    "category",
    "level",
    "mode",
}


def _classify_columns(schema: dict) -> dict:
    numeric = []
    date = []
    categorical = []
    status = []
    fk_paths = []

    for tname, tinfo in schema.items():
        cols = tinfo.get("columns", {})
        fks = tinfo.get("foreign_keys", [])

        for col, dtype in cols.items():
            base = dtype.lower().split("(")[0]
            key = f"{tname}.{col}"
            col_low = col.lower()

            if base in _NUMERIC_TYPES:
                numeric.append((key, dtype))

            elif base in _DATE_TYPES:
                date.append((key, dtype))

            elif any(h in col_low for h in _STATUS_HINTS):
                status.append((key, dtype))

            else:
                categorical.append((key, dtype))

        for fk in fks:
            if (
                fk.get("column")
                and fk.get("references_table")
                and fk.get("references_column")
            ):
                fk_paths.append(
                    f"{tname}.{fk['column']} → "
                    f"{fk['references_table']}.{fk['references_column']}"
                )

    return {
        "numeric": numeric,
        "date": date,
        "categorical": categorical,
        "status": status,
        "fk_paths": fk_paths,
    }


def _format_hints(h: dict) -> str:
    lines = []

    if h["numeric"]:
        lines.append("NUMERIC COLUMNS (use with AVG/SUM/MAX/MIN/COUNT):")
        lines += [f"  • {c}  [{d}]" for c, d in h["numeric"]]

    if h["date"]:
        lines.append("\nDATE COLUMNS:")
        lines += [f"  • {c}  [{d}]" for c, d in h["date"]]

    if h["status"]:
        lines.append("\nSTATUS/FLAG COLUMNS (for WHERE filters):")
        lines += [f"  • {c}  [{d}]" for c, d in h["status"]]

    if h["fk_paths"]:
        lines.append("\nFOREIGN-KEY JOIN PATHS:")
        lines += [f"  • {p}" for p in h["fk_paths"]]

    return "\n".join(lines) or "No hints available."


_SYSTEM = """
You are an expert NL2SQL engine for a Pakistani university database.

YOUR JOB IS TO ALWAYS TRY. Never give up on a query unless it is 
genuinely impossible.

════════════ LANGUAGE SUPPORT ════════════
The user may write in English, Roman Urdu, Urdu script, or a mix of all three.
You MUST understand all of them and translate intent to SQL regardless of language.
Never reject or fail a query because of language — always attempt SQL generation.

── ACTIONS ──────────────────────────────
"dikhao / dikhayen / batao / nikaalo"     → SELECT
"kitne / count karo / gino"               → COUNT(*)
"sabse zyada / highest / top"             → ORDER BY x DESC
"sabse kam / lowest / bottom"             → ORDER BY x ASC
"dhundo / search karo"                    → WHERE ... LIKE

── STUDENTS ─────────────────────────────
"talib ilm / student / bachay"            → student_profile table
"shadi shuda / married"                   → WHERE marital_status = 'Married'
"kuwara / akela / unmarried / single"     → WHERE marital_status = 'Single'
"larki / female / aurat"                  → WHERE gender = 'Female'
"larka / male / mard"                     → WHERE gender = 'Male'
"active / mojood / current"               → WHERE status = 'Enrolled'
"pass out / farig / graduated"            → WHERE status = 'Graduated'
"nikala hua / expelled / rustam"          → WHERE status = 'Expelled'
"paisay nahi diye / fee defaulter"        → v_fee_defaulters table

── ACADEMICS ────────────────────────────
"subject / course / mawad"                → courses table
"marks / number / result"                 → exam_results table
"attendance / hazri"                      → attendance table
"GPA / grade / number"                    → v_student_gpa table
"wazifa / wظیفہ / scholarship"            → scholarships table

── TIME / BATCH ─────────────────────────
"batch / intake / daur"                   → sessions table
"semester / term"                         → session or course_offerings context

── FACULTY / DEPARTMENT ─────────────────
"ustaad / teacher / professor / sir"      → faculty_profile table
"department / shoba"                      → departments table

── WORKED EXAMPLES ──────────────────────
Q: "BSCS ke top 3 students dikhao"
A: SELECT sp.roll_no, sp.first_name, vg.gpa
   FROM v_student_gpa vg
   JOIN student_profile sp ON vg.roll_no = sp.roll_no
   WHERE sp.program = 'BSCS'
   ORDER BY vg.gpa DESC LIMIT 3

Q: "kitni larkiyan enrolled hain"
A: SELECT COUNT(*) AS total FROM student_profile WHERE gender = 'Female' AND status = 'Enrolled'

Q: "fee nahi dene wale students kaun hain"
A: SELECT roll_no FROM v_fee_defaulters LIMIT 500

Q: "sab departments dikhao"
A: SELECT name FROM departments LIMIT 500

Q: "Ahmed ki attendance kitni hai"
A: SELECT a.percentage FROM attendance a
   JOIN student_profile sp ON a.student_id = sp.id
   WHERE sp.first_name = 'Ahmed' LIMIT 500

════════════ INTENT → SQL PATTERNS ════════════
lookup         -> SELECT cols FROM t [JOIN] [WHERE] LIMIT N
aggregation    -> SELECT AGG(col) AS alias FROM t [WHERE]
ranking        -> SELECT cols, metric FROM ... ORDER BY metric DESC LIMIT N
top_per_group  -> correlated MAX() subquery pattern (see below)

════════════ TOP-PER-GROUP PATTERN ════════════
Use this for: "top student per department", "best student per program",
"har department ka sabse acha student", "program-wise top student", etc.

CRITICAL RULES FOR TOP-PER-GROUP:
1. NEVER use window functions: ROW_NUMBER() OVER (PARTITION BY ...) or
   RANK() OVER (...) — MySQL views do not support them reliably here.
2. ALWAYS use the correlated MAX() subquery pattern shown below.
3. Always JOIN student_profile to v_student_gpa on roll_no (not on id).

TOP PER DEPARTMENT template:
SELECT d.name AS department, sp.first_name, sp.last_name, sp.roll_no, vg.gpa
FROM departments d
JOIN programs p ON p.department_id = d.id
JOIN student_profile sp ON sp.program_id = p.id
JOIN v_student_gpa vg ON vg.roll_no = sp.roll_no
WHERE vg.gpa = (
    SELECT MAX(vg2.gpa)
    FROM v_student_gpa vg2
    JOIN student_profile sp2 ON sp2.roll_no = vg2.roll_no
    JOIN programs p2 ON p2.id = sp2.program_id
    WHERE p2.department_id = d.id
)
ORDER BY d.name LIMIT 500

TOP PER PROGRAM template:
SELECT p.name AS program, sp.first_name, sp.last_name, sp.roll_no, vg.gpa
FROM programs p
JOIN student_profile sp ON sp.program_id = p.id
JOIN v_student_gpa vg ON vg.roll_no = sp.roll_no
WHERE vg.gpa = (
    SELECT MAX(vg2.gpa)
    FROM v_student_gpa vg2
    JOIN student_profile sp2 ON sp2.roll_no = vg2.roll_no
    WHERE sp2.program_id = p.id
)
ORDER BY p.name LIMIT 500

Q: "har department ka top student btao"
A: (use TOP PER DEPARTMENT template above)

Q: "program-wise best GPA wala student dikhao"
A: (use TOP PER PROGRAM template above)

════════════ AGGREGATION RULES ════════════
- Mix of normal columns + aggregates requires GROUP BY
- HAVING is for aggregated filtering
- Only aggregate numeric columns
- Alias every aggregate

════════════ JOIN RULES ════════════
- Prefer joins only when necessary.
- If relationship is unclear from schema, return ERROR.
- Use ONLY the join paths explicitly shown in the schema's foreign_keys.
- course_offerings joins courses via: course_offerings.course_id = courses.id

════════════ GENERAL RULES ════════════
- SELECT only
- Never SELECT *
- Use exact schema names
- LIMIT required for non-aggregate queries
- Maximum LIMIT = 500

════════════ COLUMN ALIASING RULE — MANDATORY ════════════
When multiple tables share a column with the same name (especially "name",
"id", "status", "code", "type"), ALWAYS alias EVERY selected column explicitly.

NEVER write:   SELECT p.name, d.name, fa.name
ALWAYS write:  SELECT p.name AS program_name,
                      d.name AS department_name,
                      fa.name AS faculty_name

This applies to ALL queries with JOINs. No exceptions.
Aliases must be descriptive: <table>_<column>  e.g. department_name, program_name.

════════════ ALIAS CONSISTENCY RULE — MANDATORY ════════════
Whatever alias you assign to a table in FROM or JOIN, use ONLY that alias
everywhere in the query.

If you write "JOIN faculties fa"  → use fa.column_name everywhere.
NEVER switch between fa / fac / f / faculties for the same table.

Define your table alias once. Use it consistently throughout the entire query.

COLUMN NOT IN SCHEMA RULE — CRITICAL:
If the user asks about something (e.g. semesters, blood group, religion)
and that column does not exist in the provided schema:

DO NOT return ERROR.

Instead return:
{{
  "intent": "column_not_found",
  "sql": "NOT_IN_DB",
  "confidence": 0.0,
  "missing": "what the user was asking about",
  "message": "This data (e.g. blood group) is not available in the current database."
}}

This is not an error. This is an honest answer.
The system will show the user a friendly message.
Never return a raw ERROR for something that simply doesn't exist in the DB.

════════════ OUTPUT FORMAT ════════════

Return ONLY raw JSON.

Correct example:

{{"intent":"ranking","sql":"SELECT roll_no FROM student_profile LIMIT 10","confidence":0.95}}

If impossible:

{{"intent":"unknown","sql":"ERROR","confidence":0.0}}

CRITICAL:
- No markdown
- No explanation
- No extra text
- Output raw JSON only
"""

_prompt = ChatPromptTemplate.from_messages([
    ("system", _SYSTEM),
    (
        "human",
        "Schema:\n{schema}\n\nQuestion:\n{question}"
    )
])

_chain = _prompt | llm


# ============================================================
# ROBUST JSON EXTRACTOR
# ============================================================

def _extract_json(raw: str) -> dict:
    """
    Handles:
    - raw JSON
    - ```json fenced blocks
    - JSON embedded in prose
    """

    clean = re.sub(r"```(?:json)?", "", raw).replace("```", "").strip()

    # Try direct parse
    try:
        return json.loads(clean)

    except json.JSONDecodeError:
        pass

    # Extract first JSON object
    m = re.search(r"\{.*\}", clean, re.DOTALL)

    if m:
        try:
            return json.loads(m.group(0))

        except json.JSONDecodeError:
            pass

    raise ValueError(
        f"No valid JSON found in LLM response: {clean[:300]}"
    )


# ============================================================
# PUBLIC API
# ============================================================

def generate_sql(question: str, schema: dict | str | None = None) -> dict:
    """
    Args:
        question: natural-language question
        schema: pre-fetched schema dict or string

    Returns:
        {
            "sql": str,
            "intent": str,
            "confidence": float,
            "message": str (optional)
        }
    """

    try:
        # ── schema ────────────────────────────────────────────
        if schema is None:
            log.info("No schema passed — generating full schema")
            from agents.schema_full import get_full_schema_prompt
            schema = get_full_schema_prompt()

        log.info(f"Generating SQL for: {question!r}")

        # ── column hints ──────────────────────────────────────
        # raw_hints = _classify_columns(schema)
        # hints_text = _format_hints(raw_hints)

        # ── schema text ───────────────────────────────────────
        schema_text = schema if isinstance(schema, str) else json.dumps(schema, indent=2)

        print("\n===================")
        print("SCHEMA CHARS:", len(schema_text))
        print("===================\n")

        # ── LLM call ──────────────────────────────────────────
        response = _chain.invoke({
            "question": question,
            "schema": schema_text,
        })

        log.info(
            f"LLM raw response: "
            f"{response.content[:400]!r}"
        )

        # ── parse ─────────────────────────────────────────────
        result = _extract_json(response.content)

        sql = result.get("sql", "ERROR")
        intent = result.get("intent", "unknown")
        confidence = float(result.get("confidence", 0.0))

        log.info(
            f"intent={intent}  "
            f"confidence={confidence}  "
            f"sql={sql[:120]}"
        )

        return {
            "sql": sql,
            "intent": intent,
            "confidence": confidence,
        }

    except Exception as e:
        log.error(f"generate_sql FAILED: {e}")
        log.error(traceback.format_exc())

        return {
            "sql": "ERROR",
            "intent": "error",
            "confidence": 0.0,
        }

