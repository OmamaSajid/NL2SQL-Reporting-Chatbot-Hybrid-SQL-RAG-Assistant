import json
from agents.data_quality_checker import check_data_quality


def run_tests():

    print("=== TEST 1: MIXED RESULT SET (MUST DETECT 4 ISSUES) ===")

    # A realistic SQL result set with deliberate, real-world anomalies mixed
    # in among clean rows — exactly the kind of thing v_student_full / a
    # joined query could return from a messy production database.
    rows = [
        {"roll_no": "BSCS-2021-01", "student_name": "Ali Hassan",  "cgpa": 3.42, "country": "Pakistan"},
        {"roll_no": "BSCS-2021-02", "student_name": "Sara Khan",   "cgpa": 3.10, "country": "Pakistan"},
        {"roll_no": "BSCS-2021-03", "student_name": "Bilal Ahmed", "cgpa": "absent", "country": "Pakistan"},  # stray string in a numeric column
        {"roll_no": "BSCS-2021-04", "student_name": "Hina Raza",   "cgpa": 2.95, "country": "000"},           # placeholder/garbage value
        {"roll_no": "BSCS-2021-05", "student_name": None,          "cgpa": 3.60, "country": "Pakistan"},      # missing value
        {"roll_no": "BSCS-2021-06", "student_name": "Usman Tariq", "cgpa": 3.75, "country": "Pakistan"},
    ]

    report = check_data_quality(rows)
    print(json.dumps(report, indent=2))

    expected_total = 3
    result = "PASS" if report["total_issues"] == expected_total else "FAIL"
    print(f"\nResult: {result} - expected {expected_total} issues, got {report['total_issues']}\n")

    print("=== TEST 2: VERIFY EACH ISSUE LOCATION IS CORRECT ===")

    expected_issues = [
        {"row_index": 2, "column": "cgpa",    "issue_type": "type_mismatch"},
        {"row_index": 3, "column": "country", "issue_type": "placeholder_value"},
        {"row_index": 4, "column": "student_name", "issue_type": "missing_value"},
    ]

    found = {(i["row_index"], i["column"]): i["issue_type"] for i in report["issues"]}

    for expected in expected_issues:
        key = (expected["row_index"], expected["column"])
        actual_type = found.get(key)
        status = "PASS" if actual_type == expected["issue_type"] else "FAIL"
        print(
            f"Row {expected['row_index']}, column '{expected['column']}' "
            f"-> expected '{expected['issue_type']}', got '{actual_type}': {status}"
        )

    print("\n=== TEST 3: CLEAN ROW (index 0, 1, 5) MUST NOT BE FLAGGED ===")
    flagged_rows = {i["row_index"] for i in report["issues"]}
    clean_rows = {0, 1, 5}
    for r in clean_rows:
        status = "PASS" if r not in flagged_rows else "FAIL"
        print(f"Row {r} (clean) correctly not flagged: {status}")

    print("\n=== TEST 4: EMPTY RESULT SET (MUST NOT CRASH) ===")
    empty_report = check_data_quality([])
    status = "PASS" if empty_report == {"total_issues": 0, "issues": [], "by_column": {}} else "FAIL"
    print(f"Empty rows handled safely: {status}")
    print(json.dumps(empty_report, indent=2))

    print("\n=== TEST 5: ALL-CLEAN RESULT SET (MUST REPORT ZERO ISSUES) ===")
    clean_only_rows = [
        {"roll_no": "BSCS-2021-07", "student_name": "Fatima Noor", "cgpa": 3.88, "country": "Pakistan"},
        {"roll_no": "BSCS-2021-08", "student_name": "Zain Malik",  "cgpa": 3.20, "country": "Pakistan"},
    ]
    clean_report = check_data_quality(clean_only_rows)
    status = "PASS" if clean_report["total_issues"] == 0 else "FAIL"
    print(f"All-clean rows produce zero issues: {status}")
    print(json.dumps(clean_report, indent=2))

    print("\n=== TEST 6: LEGITIMATE ZERO IN A COUNT-STYLE COLUMN (MUST NOT BE FLAGGED) ===")
    count_rows = [
        {"roll_no": "BSCS-2021-09", "courses_taken": "0"},   # genuinely 0 courses taken so far
        {"roll_no": "BSCS-2021-10", "courses_taken": "00"},  # padded but still a count column -> legit
    ]
    count_report = check_data_quality(count_rows)
    status = "PASS" if count_report["total_issues"] == 0 else "FAIL"
    print(f"Legit zero in 'courses_taken' not flagged: {status}")
    print(json.dumps(count_report, indent=2))


if __name__ == "__main__":
    run_tests()