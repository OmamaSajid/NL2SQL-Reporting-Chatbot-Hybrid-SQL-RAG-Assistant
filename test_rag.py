import json
from agents.rag_agent import answer_policy_question

def run_tests():
    questions = [
        "What are the rules regarding student expulsion?", # 1. Strong Match
        "What happens if a student misbehaves?",           # 2. Partial Match
        "How do I bake a chocolate cake?",                 # 3. No Match
        "",                                                # 4. Empty String
        "What is the policy for tuition fee refunds?"      # 5. Borderline
    ]
    
    for i, q in enumerate(questions, 1):
        print(f"\n{'='*60}")
        print(f"TEST {i}: {q!r}")
        print(f"{'='*60}")
        
        result = answer_policy_question(q)
        print("\nFINAL RESULT:")
        print(json.dumps(result, indent=2))

if __name__ == "__main__":
    run_tests()
