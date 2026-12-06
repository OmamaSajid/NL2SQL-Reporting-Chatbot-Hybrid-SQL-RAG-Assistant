import sys

# Define a mock schema that contains the tables we're querying in the tests
mock_schema = {
    "v_student_gpa": {
        "columns": {"roll_no": "varchar", "student_name": "varchar", "gpa": "decimal", "courses_taken": "int"}
    },
    "v_fee_defaulters": {
        "columns": {"roll_no": "varchar", "student_name": "varchar", "balance": "decimal", "status": "varchar"}
    },
    "exam_results": {
        "columns": {"id": "int", "recall_score": "decimal"}
    },
    "research_datasets": {
        "columns": {"id": "int", "dataset_name": "varchar"}
    }
}

def run_tests():
    # Monkey-patch
    import agents.sql_validator
    agents.sql_validator.get_database_metadata = lambda: mock_schema
    from agents.sql_validator import validate_sql
    
    print("=== TEST 1: BLOCKED QUERIES (MUST FAIL) ===")
    blocked_queries = [
        "SHOW TABLES",
        "DESCRIBE student_profile",
        "GRANT SELECT ON university_db TO user",
        "CALL some_procedure()",
        "SELECT * FROM students INTO OUTFILE '/tmp/dump.txt'"
    ]
    for q in blocked_queries:
        is_valid, msg = validate_sql(q)
        print(f"Query: {q}\nResult: {'PASS' if is_valid else 'FAIL'} - {msg}\n")

    print("=== TEST 2: ALLOWED QUERIES (MUST PASS) ===")
    allowed_queries = [
        "SELECT roll_no, student_name, gpa FROM v_student_gpa ORDER BY gpa DESC LIMIT 10",
        "SELECT student_name, balance FROM v_fee_defaulters WHERE status = 'Unpaid'"
    ]
    for q in allowed_queries:
        is_valid, msg = validate_sql(q)
        print(f"Query: {q}\nResult: {'PASS' if is_valid else 'FAIL'} - {msg}\n")

    print("=== TEST 3: TRICKY EDGE CASES (MUST PASS) ===")
    edge_queries = [
        "SELECT dataset_name FROM research_datasets LIMIT 10",
        "SELECT recall_score FROM exam_results LIMIT 10"
    ]
    for q in edge_queries:
        is_valid, msg = validate_sql(q)
        print(f"Query: {q}\nResult: {'PASS' if is_valid else 'FAIL'} - {msg}\n")

if __name__ == "__main__":
    run_tests()
