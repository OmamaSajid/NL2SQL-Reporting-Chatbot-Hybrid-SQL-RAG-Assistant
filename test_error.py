import logging
import json
from unittest.mock import patch, MagicMock
import sys

# Mock MySQLConnectionPool before importing app
sys.modules['mysql.connector.pooling'] = MagicMock()
sys.modules['agents.schema_retriever'] = MagicMock()

from app import app

# Set up logging to console so we can capture it
logging.basicConfig(level=logging.ERROR)

def mock_supervisor(question):
    return {"route": "SQL"}

def mock_get_relevant_schema(question, top_k):
    return {"fake_table": {}}

def mock_generate_sql(question, schema):
    return {"sql": "SELECT * FROM nonexistent_table LIMIT 10", "intent": "test", "confidence": 0.99}

def mock_validate_sql(sql):
    return True, "Valid"

def mock_get_db():
    raise Exception("MySQL Error 1146: Table 'university_db.nonexistent_table' doesn't exist")

def mock_repair_sql(question, failed_sql, error, schema):
    # This prevents the test from looping 4 times through an LLM.
    # It just returns ERROR to trigger the final failure immediately.
    return {"sql": "ERROR"}

def run_test():
    print("=== SERVER LOGS (Simulated) ===")
    
    with patch('workflows.sql_workflow.supervisor_agent', side_effect=mock_supervisor), \
         patch('workflows.sql_workflow.get_relevant_schema', side_effect=mock_get_relevant_schema), \
         patch('workflows.sql_workflow.generate_sql', side_effect=mock_generate_sql), \
         patch('workflows.sql_workflow.validate_sql', side_effect=mock_validate_sql), \
         patch('workflows.sql_workflow.repair_sql', side_effect=mock_repair_sql), \
         patch('agents.sql_executor.get_db', side_effect=mock_get_db):
        
        with app.test_client() as client:
            response = client.post('/query', json={"question": "Show me nonexistent data"})
            
            print("\n=== FRONTEND JSON RESPONSE ===")
            print(json.dumps(response.get_json(), indent=2))

if __name__ == "__main__":
    run_test()
