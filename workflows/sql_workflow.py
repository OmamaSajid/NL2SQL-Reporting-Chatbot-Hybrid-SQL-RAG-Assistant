# import logging
# import traceback
# import re
# import json

# from agents.supervisor import supervisor_agent
# from agents.sql_agent import generate_sql
# from agents.sql_validator import validate_sql
# from agents.sql_executor import execute_sql
# from agents.sql_repair_agent import repair_sql
# from agents.schema_full import get_full_schema_prompt
# from agents.fallback_suggester import suggest_alternatives
# from agents.response_builder import build_response

# log = logging.getLogger("sql_workflow")
# if not log.handlers:
#     h = logging.StreamHandler()
#     h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s %(message)s"))
#     log.addHandler(h)

# log.setLevel(logging.INFO)

# MAX_VALIDATION_REPAIR_ATTEMPTS = 2
# MAX_EXECUTION_REPAIR_ATTEMPTS = 1
# CONFIDENCE_THRESHOLD = 0.4

# def extract_column_name(error_msg: str) -> str:
#     m = re.search(r"Column not found in schema: '([^']+)'", error_msg)
#     if m:
#         return m.group(1)
#     return "unknown"

# def run_sql_workflow(question: str, skip_routing: bool = False) -> dict:

#     try:
#         log.info(f"Question: {question!r}")

#         # =====================================
#         # STEP 1 - SUPERVISOR
#         # =====================================
#         if not skip_routing:
#             route = supervisor_agent(question)
#             log.info(f"Supervisor → {route}")

#             if route["route"] != "SQL":
#                 return build_response(success=False, route=route['route'], message=f"Question routed to {route['route']}")

#         # =====================================
#         # STEP 2 - SCHEMA (ONLY ONCE)
#         # =====================================
#         schema_str = get_full_schema_prompt()
#         if not schema_str:
#             return build_response(success=False, route="SQL", reason="DB_ERROR", message="No schema available")
            
#         try:
#             schema_dict = json.loads(schema_str)
#             schema_tables = list(schema_dict.keys())
#         except Exception:
#             schema_tables = []
            
#         log.info(f"Schema tables: {schema_tables}")

#         # =====================================
#         # STEP 3 - SQL GENERATION
#         # =====================================
#         gen = generate_sql(question, schema=schema_str)

#         sql = gen.get("sql", "ERROR")
#         intent = gen.get("intent", "unknown")
#         confidence = gen.get("confidence", 0.0)

#         log.info(f"Generated SQL ({intent}, conf={confidence}): {sql}")

#         if sql == "NOT_IN_DB" or sql == "ERROR_COLUMN_MISSING":
#             suggestion = suggest_alternatives(question, schema_str)
#             return build_response(success=False, route="SQL", reason="NOT_IN_DB", message=suggestion)

#         if sql == "ERROR":
#             return build_response(success=False, route="SQL", reason="DB_ERROR", message="SQL generation failed")

#         # =====================================
#         # LOW CONFIDENCE SAFETY CHECK
#         # =====================================
#         if confidence < CONFIDENCE_THRESHOLD:
#             log.warning(f"Low confidence SQL detected: {confidence}")

#         # =====================================
#         # STEP 4 - VALIDATION + REPAIR LOOP
#         # =====================================
#         for attempt in range(MAX_VALIDATION_REPAIR_ATTEMPTS + 1):

#             valid, message = validate_sql(sql)
#             log.info(f"Validation {attempt+1}: {valid} | {message}")

#             if valid:
#                 break

#             if attempt == MAX_VALIDATION_REPAIR_ATTEMPTS:
#                 log.error(f"Final validation failure for query: {sql} | Error: {message}")
#                 if "Column not found in schema" in message:
#                     suggestion = suggest_alternatives(question, schema_str)
#                     return build_response(success=False, route="SQL", reason="NOT_IN_DB", message=suggestion)
#                 return build_response(success=False, route="SQL", reason="DB_ERROR")

#             log.info("Attempting repair (validation error)...")

#             repaired = repair_sql(
#                 question=question,
#                 failed_sql=sql,
#                 error=message,
#                 schema=schema_dict
#             )

#             sql = repaired.get("sql", "ERROR")

#             if sql == "NOT_IN_DB" or sql == "ERROR_COLUMN_MISSING":
#                 suggestion = suggest_alternatives(question, schema_str)
#                 return build_response(success=False, route="SQL", reason="NOT_IN_DB", message=suggestion)

#             if sql == "ERROR":
#                 log.error(f"Repair failed for validation error: {message}")
#                 return build_response(success=False, route="SQL", reason="DB_ERROR")

#         # =====================================
#         # STEP 5 - EXECUTION
#         # =====================================
#         exec_result = execute_sql(sql)

#         log.info(f"Execution result: {exec_result}")

#         if exec_result["success"]:
#             # If 0 rows are returned, it might trigger the NO_RESULTS logic but we'll let the main workflow or fallback suggester handle that if requested, or just return here.
#             # The user asked: "When SQL returns 0 rows OR hits NOT_IN_DB, don't just stop. Add one more LLM call"
#             if not exec_result.get("rows") or len(exec_result["rows"]) == 0:
#                 suggestion = suggest_alternatives(question, schema_str)
#                 return build_response(success=False, route="SQL", reason="NO_RESULTS", message=suggestion)
#              data_quality = exec_result.get("data_quality", {"total_issues": 0, "issues": [], "by_column": {}})
    

#             data = {
#                 "question": question,
#                 "sql": sql,
#                 "intent": intent,
#                 "confidence": confidence,
#                 "rows": exec_result.get("rows"),
#                 "count": exec_result.get("count"),
#                 "execution_time": exec_result.get("execution_time"),
#                 "schema_used": schema_tables
#             }
#             return build_response(success=True, route="SQL", data=data)

#         # =====================================
#         # STEP 6 - POST EXECUTION REPAIR LOOP
#         # =====================================
#         internal_exec_error = exec_result.get("internal_error", exec_result.get("error", "Unknown error"))
#         exec_error = exec_result.get("error", "Unknown error")

#         for attempt in range(MAX_EXECUTION_REPAIR_ATTEMPTS + 1):

#             log.info(f"Post-exec repair {attempt+1}: {internal_exec_error}")

#             repaired = repair_sql(
#                 question=question,
#                 failed_sql=sql,
#                 error=internal_exec_error,
#                 schema=schema_dict
#             )

#             sql = repaired.get("sql", "ERROR")

#             if sql == "NOT_IN_DB" or sql == "ERROR_COLUMN_MISSING":
#                 suggestion = suggest_alternatives(question, schema_str)
#                 return build_response(success=False, route="SQL", reason="NOT_IN_DB", message=suggestion)

#             if sql == "ERROR":
#                 break

#             valid, message = validate_sql(sql)

#             if not valid:
#                 internal_exec_error = message
#                 continue

#             exec_result = execute_sql(sql)

#             if exec_result["success"]:
#                 if not exec_result.get("rows") or len(exec_result["rows"]) == 0:
#                     suggestion = suggest_alternatives(question, schema_str)
#                     return build_response(success=False, route="SQL", reason="NO_RESULTS", message=suggestion)
#                 data_quality = exec_result.get("data_quality", {"total_issues": 0, "issues": [], "by_column": {}})

#                 data = {
#                     "question": question,
#                     "sql": sql,
#                     "intent": intent,
#                     "repaired": True,
#                     "confidence": repaired.get("confidence", 0.0),
#                     "rows": exec_result.get("rows"),
#                     "count": exec_result.get("count"),
#                     "execution_time": exec_result.get("execution_time"),
#                     "schema_used": schema_tables
#                 }
#                 return build_response(success=True, route="SQL", data=data)

#             internal_exec_error = exec_result.get("internal_error", exec_result.get("error", internal_exec_error))

#         # =====================================
#         # FINAL FAILURE
#         # =====================================
#         log.error(f"Final execution failure for query: {sql} | Error: {internal_exec_error}")
        
#         if "Column not found in schema" in internal_exec_error:
#             suggestion = suggest_alternatives(question, schema_str)
#             return build_response(success=False, route="SQL", reason="NOT_IN_DB", message=suggestion)

#         return build_response(success=False, route="SQL", reason="DB_ERROR")

#     except Exception as e:
#         log.error(f"Workflow crash: {e}\n{traceback.format_exc()}")
#         return build_response(success=False, route="SQL", reason="DB_ERROR")

# if __name__ == "__main__":
#     logging.basicConfig(level=logging.INFO)
#     tests = [
#         "Show top 10 students by CGPA",
#         "Department wise student count"
#     ]
#     for q in tests:
#         print("\n" + "=" * 60)
#         print("Q:", q)
#         print(run_sql_workflow(q))
import logging
import traceback
import re
import json

from agents.supervisor import supervisor_agent
from agents.sql_agent import generate_sql
from agents.sql_validator import validate_sql
from agents.sql_executor import execute_sql
from agents.sql_repair_agent import repair_sql
from agents.schema_full import get_full_schema_prompt
from agents.fallback_suggester import suggest_alternatives
from agents.response_builder import build_response

log = logging.getLogger("sql_workflow")
if not log.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s %(message)s"))
    log.addHandler(h)

log.setLevel(logging.INFO)

MAX_VALIDATION_REPAIR_ATTEMPTS = 2
MAX_EXECUTION_REPAIR_ATTEMPTS = 1
CONFIDENCE_THRESHOLD = 0.4

def extract_column_name(error_msg: str) -> str:
    m = re.search(r"Column not found in schema: '([^']+)'", error_msg)
    if m:
        return m.group(1)
    return "unknown"

def run_sql_workflow(question: str, skip_routing: bool = False) -> dict:

    try:
        log.info(f"Question: {question!r}")

        # =====================================
        # STEP 1 - SUPERVISOR
        # =====================================
        if not skip_routing:
            route = supervisor_agent(question)
            log.info(f"Supervisor → {route}")

            if route["route"] != "SQL":
                return build_response(success=False, route=route['route'], message=f"Question routed to {route['route']}")

        # =====================================
        # STEP 2 - SCHEMA (ONLY ONCE)
        # =====================================
        schema_str = get_full_schema_prompt()
        if not schema_str:
            return build_response(success=False, route="SQL", reason="DB_ERROR", message="No schema available")
            
        try:
            schema_dict = json.loads(schema_str)
            schema_tables = list(schema_dict.keys())
        except Exception:
            schema_tables = []
            
        log.info(f"Schema tables: {schema_tables}")

        # =====================================
        # STEP 3 - SQL GENERATION
        # =====================================
        gen = generate_sql(question, schema=schema_str)

        sql = gen.get("sql", "ERROR")
        intent = gen.get("intent", "unknown")
        confidence = gen.get("confidence", 0.0)

        log.info(f"Generated SQL ({intent}, conf={confidence}): {sql}")

        if sql == "NOT_IN_DB" or sql == "ERROR_COLUMN_MISSING":
            suggestion = suggest_alternatives(question, schema_str)
            return build_response(success=False, route="SQL", reason="NOT_IN_DB", message=suggestion)

        if sql == "ERROR":
            return build_response(success=False, route="SQL", reason="DB_ERROR", message="SQL generation failed")

        # =====================================
        # LOW CONFIDENCE SAFETY CHECK
        # =====================================
        if confidence < CONFIDENCE_THRESHOLD:
            log.warning(f"Low confidence SQL detected: {confidence}")

        # =====================================
        # STEP 4 - VALIDATION + REPAIR LOOP
        # =====================================
        for attempt in range(MAX_VALIDATION_REPAIR_ATTEMPTS + 1):

            valid, message = validate_sql(sql)
            log.info(f"Validation {attempt+1}: {valid} | {message}")

            if valid:
                break

            if attempt == MAX_VALIDATION_REPAIR_ATTEMPTS:
                log.error(f"Final validation failure for query: {sql} | Error: {message}")
                if "Column not found in schema" in message:
                    suggestion = suggest_alternatives(question, schema_str)
                    return build_response(success=False, route="SQL", reason="NOT_IN_DB", message=suggestion)
                return build_response(success=False, route="SQL", reason="DB_ERROR")

            log.info("Attempting repair (validation error)...")

            repaired = repair_sql(
                question=question,
                failed_sql=sql,
                error=message,
                schema=schema_dict
            )

            sql = repaired.get("sql", "ERROR")

            if sql == "NOT_IN_DB" or sql == "ERROR_COLUMN_MISSING":
                suggestion = suggest_alternatives(question, schema_str)
                return build_response(success=False, route="SQL", reason="NOT_IN_DB", message=suggestion)

            if sql == "ERROR":
                log.error(f"Repair failed for validation error: {message}")
                return build_response(success=False, route="SQL", reason="DB_ERROR")

        # =====================================
        # STEP 5 - EXECUTION
        # =====================================
        exec_result = execute_sql(sql)

        log.info(f"Execution result: {exec_result}")

        if exec_result["success"]:
            # If 0 rows are returned, it might trigger the NO_RESULTS logic but we'll let the main workflow or fallback suggester handle that if requested, or just return here.
            # The user asked: "When SQL returns 0 rows OR hits NOT_IN_DB, don't just stop. Add one more LLM call"
            if not exec_result.get("rows") or len(exec_result["rows"]) == 0:
                suggestion = suggest_alternatives(question, schema_str)
                return build_response(success=False, route="SQL", reason="NO_RESULTS", message=suggestion)

            # Include data_quality in the response
            data_quality = exec_result.get("data_quality", {"total_issues": 0, "issues": [], "by_column": {}})

            data = {
                "question": question,
                "sql": sql,
                "intent": intent,
                "confidence": confidence,
                "rows": exec_result.get("rows"),
                "count": exec_result.get("count"),
                "execution_time": exec_result.get("execution_time"),
                "schema_used": schema_tables,
                "data_quality": data_quality
            }
            return build_response(success=True, route="SQL", data=data)

        # =====================================
        # STEP 6 - POST EXECUTION REPAIR LOOP
        # =====================================
        internal_exec_error = exec_result.get("internal_error", exec_result.get("error", "Unknown error"))
        exec_error = exec_result.get("error", "Unknown error")

        for attempt in range(MAX_EXECUTION_REPAIR_ATTEMPTS + 1):

            log.info(f"Post-exec repair {attempt+1}: {internal_exec_error}")

            repaired = repair_sql(
                question=question,
                failed_sql=sql,
                error=internal_exec_error,
                schema=schema_dict
            )

            sql = repaired.get("sql", "ERROR")

            if sql == "NOT_IN_DB" or sql == "ERROR_COLUMN_MISSING":
                suggestion = suggest_alternatives(question, schema_str)
                return build_response(success=False, route="SQL", reason="NOT_IN_DB", message=suggestion)

            if sql == "ERROR":
                break

            valid, message = validate_sql(sql)

            if not valid:
                internal_exec_error = message
                continue

            exec_result = execute_sql(sql)

            if exec_result["success"]:
                if not exec_result.get("rows") or len(exec_result["rows"]) == 0:
                    suggestion = suggest_alternatives(question, schema_str)
                    return build_response(success=False, route="SQL", reason="NO_RESULTS", message=suggestion)

                # Include data_quality in the response
                data_quality = exec_result.get("data_quality", {"total_issues": 0, "issues": [], "by_column": {}})

                data = {
                    "question": question,
                    "sql": sql,
                    "intent": intent,
                    "repaired": True,
                    "confidence": repaired.get("confidence", 0.0),
                    "rows": exec_result.get("rows"),
                    "count": exec_result.get("count"),
                    "execution_time": exec_result.get("execution_time"),
                    "schema_used": schema_tables,
                    "data_quality": data_quality
                }
                return build_response(success=True, route="SQL", data=data)

            internal_exec_error = exec_result.get("internal_error", exec_result.get("error", internal_exec_error))

        # =====================================
        # FINAL FAILURE
        # =====================================
        log.error(f"Final execution failure for query: {sql} | Error: {internal_exec_error}")
        
        if "Column not found in schema" in internal_exec_error:
            suggestion = suggest_alternatives(question, schema_str)
            return build_response(success=False, route="SQL", reason="NOT_IN_DB", message=suggestion)

        return build_response(success=False, route="SQL", reason="DB_ERROR")

    except Exception as e:
        log.error(f"Workflow crash: {e}\n{traceback.format_exc()}")
        return build_response(success=False, route="SQL", reason="DB_ERROR")

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    tests = [
        "Show top 10 students by CGPA",
        "Department wise student count"
    ]
    for q in tests:
        print("\n" + "=" * 60)
        print("Q:", q)
        print(run_sql_workflow(q))