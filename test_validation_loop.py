import logging
import sys
from unittest.mock import patch, MagicMock

sys.modules['mysql.connector.pooling'] = MagicMock()
sys.modules['agents.schema_retriever'] = MagicMock()

def mock_supervisor(question):
    return {"route": "SQL"}

def mock_get_relevant_schema(question, top_k):
    return {"fake_table": {}}

def mock_generate_sql(question, schema):
    return {"sql": "SELECT bad_column FROM table", "intent": "test", "confidence": 0.99}

def mock_validate_sql(sql):
    return False, "Validation error: Bad column"

def mock_repair_sql(question, failed_sql, error, schema):
    return {"sql": "SELECT bad_column_repaired FROM table"}

def run_test():
    print("=== TEST 2: Validation Loop (Should stop at Attempt 2) ===")
    
    with patch('workflows.sql_workflow.supervisor_agent', side_effect=mock_supervisor), \
         patch('workflows.sql_workflow.get_relevant_schema', side_effect=mock_get_relevant_schema), \
         patch('workflows.sql_workflow.generate_sql', side_effect=mock_generate_sql), \
         patch('workflows.sql_workflow.validate_sql', side_effect=mock_validate_sql), \
         patch('workflows.sql_workflow.repair_sql', side_effect=mock_repair_sql):
        
        from workflows.sql_workflow import run_sql_workflow
        result = run_sql_workflow("Test validation loop")
        print("\n=== FINAL RESULT ===")
        print(result)

if __name__ == "__main__":
    run_test()
