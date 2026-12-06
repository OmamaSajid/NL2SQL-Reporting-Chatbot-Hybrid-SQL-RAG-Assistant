import json
from agents.supervisor import supervisor_agent

def run_tests():
    sql_questions = [
        'show top students by GPA', 
        'which students have unpaid fees', 
        'who teaches artificial intelligence', 
        'list female students in BSCS', 
        'what grade did Ali Hassan get in CS301'
    ]
    
    policy_questions = [
        'what is the attendance policy', 
        'can I get a fee refund if I drop a course', 
        'what are the rules for repeating a semester', 
        'what disciplinary action is taken for cheating', 
        'what is the medical certificate requirement'
    ]
    
    hybrid_questions = [
        'which students have poor attendance and what are the consequences', 
        'show fee defaulters and explain the late fee policy', 
        'list students on academic probation and what that means'
    ]
    
    out_of_scope_questions = [
        'what is the best restaurant in Islamabad', 
        'tell me a joke', 
        'how do I fix my laptop', 
        'what time is it'
    ]
    
    all_questions = (
        [("SQL", q) for q in sql_questions] +
        [("POLICY", q) for q in policy_questions] +
        [("HYBRID", q) for q in hybrid_questions] +
        [("OUT_OF_SCOPE", q) for q in out_of_scope_questions]
    )
    
    for expected, q in all_questions:
        result = supervisor_agent(q)
        actual = result["route"]
        raw = result.get("_raw", "N/A")
        
        status = "[PASS]" if expected == actual else "[FAIL]"
        
        print(f"{status} | Expected: {expected:<12} | Actual: {actual:<12} | Raw: {raw!r:<15} | Q: {q}")

if __name__ == "__main__":
    import logging
    run_tests()
