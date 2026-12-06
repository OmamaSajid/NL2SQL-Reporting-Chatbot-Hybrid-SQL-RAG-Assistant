import json
import sys
from unittest.mock import MagicMock

# Mock dependencies
sys.modules['mysql.connector.pooling'] = MagicMock()
sys.modules['agents.schema_retriever'] = MagicMock()

from app import app

def run_tests():
    # Force rate limiter to stay active during testing
    app.config["RATELIMIT_ENABLED"] = True
    
    with app.test_client() as client:
        print("=== TEST 1: Rate Limiter (11 Requests) ===")
        for i in range(1, 12):
            # Pass a fake IP just in case
            response = client.post('/query', json={"question": "Test"}, environ_base={'REMOTE_ADDR': '127.0.0.1'})
            if i == 11:
                print(f"Request {i}: HTTP {response.status_code}")
                print(json.dumps(response.get_json(), indent=2))
            elif response.status_code == 429:
                print(f"FAILED EARLY AT REQUEST {i}!!")

if __name__ == "__main__":
    run_tests()
