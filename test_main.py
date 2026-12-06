import json
import logging
from workflows.main_workflow import run_query

# We'll allow INFO logs to see the routing and SQL/RAG execution
logging.basicConfig(level=logging.INFO)

def run_tests():
    tests = [
        ("SQL", "show top 5 students by GPA"),
        ("POLICY", "what is the attendance policy"),
        ("HYBRID", "show fee defaulters and explain the late payment penalty"),
        ("OUT_OF_SCOPE", "what is the capital of France"),
        ("EMPTY STRING", "")
    ]
    
    for label, q in tests:
        print(f"\n{'='*80}")
        print(f"TEST ({label}): {q!r}")
        print(f"{'='*80}")
        
        result = run_query(q)
        
        print("\nFINAL RAW JSON RESPONSE:")
        print(json.dumps(result, indent=2, default=str))

if __name__ == "__main__":
    run_tests()
