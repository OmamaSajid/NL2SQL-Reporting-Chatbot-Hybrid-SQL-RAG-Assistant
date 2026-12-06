import json
import os

# Mock DB rows that would normally be returned by INFORMATION_SCHEMA
mock_tables = ["student_account", "faculty_profile", "v_student_gpa", "v_fee_defaulters", "attendance"]
mock_columns = {
    "student_account": [
        {"COLUMN_NAME": "id", "DATA_TYPE": "int"},
        {"COLUMN_NAME": "roll_no", "DATA_TYPE": "varchar"},
        {"COLUMN_NAME": "cnic", "DATA_TYPE": "varchar"},
        {"COLUMN_NAME": "email", "DATA_TYPE": "varchar"},
        {"COLUMN_NAME": "password", "DATA_TYPE": "varchar"},
        {"COLUMN_NAME": "last_login", "DATA_TYPE": "datetime"},
        {"COLUMN_NAME": "status", "DATA_TYPE": "varchar"}
    ],
    "faculty_profile": [
        {"COLUMN_NAME": "id", "DATA_TYPE": "int"},
        {"COLUMN_NAME": "employee_id", "DATA_TYPE": "varchar"},
        {"COLUMN_NAME": "first_name", "DATA_TYPE": "varchar"},
        {"COLUMN_NAME": "salary", "DATA_TYPE": "decimal"},
        {"COLUMN_NAME": "cnic", "DATA_TYPE": "varchar"},
        {"COLUMN_NAME": "dob", "DATA_TYPE": "date"},
        {"COLUMN_NAME": "phone", "DATA_TYPE": "varchar"},
        {"COLUMN_NAME": "address", "DATA_TYPE": "text"}
    ],
    "v_student_gpa": [
        {"COLUMN_NAME": "roll_no", "DATA_TYPE": "varchar"},
        {"COLUMN_NAME": "student_name", "DATA_TYPE": "varchar"},
        {"COLUMN_NAME": "gpa", "DATA_TYPE": "decimal"},
        {"COLUMN_NAME": "courses_taken", "DATA_TYPE": "int"}
    ],
    "v_fee_defaulters": [
        {"COLUMN_NAME": "roll_no", "DATA_TYPE": "varchar"},
        {"COLUMN_NAME": "student_name", "DATA_TYPE": "varchar"},
        {"COLUMN_NAME": "balance", "DATA_TYPE": "decimal"}
    ]
}

def mock_load_schema():
    json_path = "schemas/schema_metadata.json"
    rich_meta = {}
    if os.path.exists(json_path):
        with open(json_path, "r", encoding="utf-8") as f:
            rich_meta = json.load(f)

    metadata = {}
    
    for table in mock_tables:
        if table not in rich_meta:
            continue

        table_rich = rich_meta[table]
        sensitive_cols = set(table_rich.get("sensitive_columns", []))

        metadata[table] = {
            "columns": {},
            "column_descriptions": {},
            "primary_keys": [],
            "foreign_keys": [],
            "description": table_rich.get("description", ""),
            "questions_answered": table_rich.get("questions_answered", []),
            "join_paths": table_rich.get("join_paths", ""),
            "is_preferred_view": table_rich.get("is_preferred_view", False)
        }

        if "use_instead_of" in table_rich:
            metadata[table]["use_instead_of"] = table_rich["use_instead_of"]

        # Simulate column fetching
        for r in mock_columns.get(table, []):
            col_name = r["COLUMN_NAME"]
            if col_name in sensitive_cols:
                continue

            metadata[table]["columns"][col_name] = r["DATA_TYPE"]
            if col_name in table_rich.get("columns", {}):
                metadata[table]["column_descriptions"][col_name] = table_rich["columns"][col_name]
                
    return metadata

def test_schema():
    meta = mock_load_schema()
    
    # Dump the specific tables requested by the user
    print("\n--- v_student_gpa ---")
    print(json.dumps(meta.get("v_student_gpa"), indent=2))
    
    print("\n--- v_fee_defaulters ---")
    print(json.dumps(meta.get("v_fee_defaulters"), indent=2))
    
    print("\n--- faculty_profile ---")
    print(json.dumps(meta.get("faculty_profile"), indent=2))
    
    print("\n--- VERIFICATION OF SENSITIVE COLUMNS ---")
    sa = meta.get("student_account", {}).get("columns", {})
    fp = meta.get("faculty_profile", {}).get("columns", {})
    
    if "password" not in sa:
        print("SUCCESS: student_account.password does NOT appear in loaded schema.")
    else:
        print("FAIL: student_account.password was found!")
        
    if "cnic" not in sa:
        print("SUCCESS: student_account.cnic does NOT appear in loaded schema.")
    else:
        print("FAIL: student_account.cnic was found!")
        
    if "salary" not in fp:
        print("SUCCESS: faculty_profile.salary does NOT appear in loaded schema.")
    else:
        print("FAIL: faculty_profile.salary was found!")
        
    if "dob" not in fp:
        print("SUCCESS: faculty_profile.dob does NOT appear in loaded schema.")
    else:
        print("FAIL: faculty_profile.dob was found!")

if __name__ == "__main__":
    test_schema()
