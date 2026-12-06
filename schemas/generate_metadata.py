# import json
# import mysql.connector

# DB_CONFIG = {
#     "host": "localhost",
#     "user": "root",
#     "password": "",
#     "database": "anomaly_db"
# }

# conn = mysql.connector.connect(**DB_CONFIG)
# cursor = conn.cursor()

# cursor.execute("SHOW TABLES")
# tables = cursor.fetchall()

# metadata = {}

# for table in tables:

#     table_name = table[0]

#     cursor.execute(f"SHOW COLUMNS FROM {table_name}")
#     columns = cursor.fetchall()

#     metadata[table_name] = {
#         "columns": [col[0] for col in columns]
#     }

# with open("schemas/schema_metadata.json", "w") as f:
#     json.dump(metadata, f, indent=4)

# print("Done")
import json
import mysql.connector

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "anomaly_db"
}

conn = mysql.connector.connect(**DB_CONFIG)
cursor = conn.cursor()

cursor.execute("SHOW TABLES")
tables = cursor.fetchall()

metadata = {}

for table in tables:
    table_name = table[0]

    cursor.execute(f"SHOW COLUMNS FROM {table_name}")
    columns = cursor.fetchall()

    # ✅ FIX: convert to DICT (NOT list)
    col_dict = {}

    for col in columns:
        col_name = col[0]
        col_type = col[1]
        col_dict[col_name] = col_type

    metadata[table_name] = {
        "columns": col_dict
    }

cursor.close()
conn.close()

with open("schemas/schema_metadata.json", "w") as f:
    json.dump(metadata, f, indent=4)

print("Done - schema generated correctly")