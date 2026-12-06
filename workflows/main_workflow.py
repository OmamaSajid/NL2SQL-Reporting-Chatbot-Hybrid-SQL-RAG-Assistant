import logging
from agents.supervisor import supervisor_agent
from workflows.sql_workflow import run_sql_workflow
from agents.rag_agent import answer_policy_question
from agents.response_builder import build_response
from agents.data_quality_checker import check_data_quality  # ← ADD THIS

log = logging.getLogger("main_workflow")
if not log.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s %(message)s"))
    log.addHandler(h)
log.setLevel(logging.INFO)

POLICY_SIGNALS = ["policy", "rule", "regulation", "allowed", 
                  "procedure", "criteria", "what happens", 
                  "kya hoga", "qanoon", "wazifa eligibility"]

DATA_SIGNALS = ["show", "list", "dikhao", "kitne", "count", 
                "display", "get", "fetch", "students", "faculty"]

def should_try_policy_fallback(question: str) -> bool:
    q = question.lower()
    if any(s in q for s in DATA_SIGNALS):
        return False  # clearly a data question, skip RAG
    if any(s in q for s in POLICY_SIGNALS):
        return True   # clearly a policy question, try RAG
    return False      # when in doubt, don't try RAG

def run_query(question: str) -> dict:
    try:
        # 1. Route the question using the supervisor
        route_info = supervisor_agent(question)
        route = route_info.get("route", "SQL")
        log.info(f"Main Workflow -> Route Selected: {route}")
        
        # 2. Handle OUT_OF_SCOPE explicitly
        if route == "OUT_OF_SCOPE":
            return build_response(success=False, route="OUT_OF_SCOPE", reason="OUT_OF_SCOPE")
            
        # 3. Handle POLICY
        elif route == "POLICY":
            policy_result = answer_policy_question(question)
            if not policy_result.get("success"):
                return build_response(success=False, route="POLICY", message=policy_result.get("answer"))
            return build_response(success=True, route="POLICY", data={"answer": policy_result.get("answer"), "sources": policy_result.get("sources")})
            
        # 4. Handle HYBRID
        elif route == "HYBRID":
            sql_result = run_sql_workflow(question, skip_routing=True)
            policy_result = answer_policy_question(question)
            
            # ✅ ADD: Ensure data_quality is preserved for SQL part
            sql_data = sql_result.get("data") if sql_result.get("success") else None
            if sql_data and "data_quality" not in sql_data:
                rows = sql_data.get("rows", [])
                if rows:
                    sql_data["data_quality"] = check_data_quality(rows)
                else:
                    sql_data["data_quality"] = {"total_issues": 0, "issues": [], "by_column": {}}
            
            data = {
                "sql_result": sql_data,
                "policy_result": {
                    "answer": policy_result.get("answer"), 
                    "sources": policy_result.get("sources")
                } if policy_result.get("success") else None
            }
            return build_response(success=(sql_result.get("success") or policy_result.get("success", False)), route="HYBRID", data=data)
            
        # 5. Handle SQL (and default fallback to SQL)
        else:
            if route not in ["SQL", "POLICY", "HYBRID", "OUT_OF_SCOPE"]:
                log.warning(f"Unknown route '{route}' encountered. Falling back to SQL.")
                route = "SQL"
                
            sql_result = run_sql_workflow(question, skip_routing=True)
            
            # ✅ ADD: Ensure data_quality is preserved in the SQL result
            if sql_result.get("success") and sql_result.get("data"):
                if "data_quality" not in sql_result["data"]:
                    rows = sql_result["data"].get("rows", [])
                    if rows:
                        sql_result["data"]["data_quality"] = check_data_quality(rows)
                    else:
                        sql_result["data"]["data_quality"] = {"total_issues": 0, "issues": [], "by_column": {}}
            
            # Fallback logic:
            if not sql_result.get("success") and sql_result.get("reason") == "NO_RESULTS":
                log.info("SQL returned NO_RESULTS (0 rows). This is a valid empty result — skipping POLICY fallback.")
                return sql_result
            
            if not sql_result.get("success") and sql_result.get("reason") == "NOT_IN_DB":
                if should_try_policy_fallback(question):
                    log.info("SQL returned NOT_IN_DB. Attempting POLICY fallback.")
                    policy_result = answer_policy_question(question)
                    
                    if policy_result.get("success"):
                        log.info("POLICY fallback succeeded.")
                        return build_response(
                            success=True, 
                            route="POLICY", 
                            data={"answer": policy_result.get("answer"), "sources": policy_result.get("sources")}
                        )
                    else:
                        log.info("POLICY fallback also failed. Returning original SQL fallback suggestion.")
                        return sql_result
                else:
                    log.info("SQL returned NOT_IN_DB, but question looks like a data query. Skipping POLICY fallback.")
                    return sql_result
            
            return sql_result

    except Exception as e:
        log.error(f"Main Workflow failed: {e}")
        return build_response(success=False, route="ERROR", message="An internal error occurred while routing your query.")