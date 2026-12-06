# # agents/sql_executor.py

# import mysql.connector

# from config.database import (
#     DB_CONFIG
# )


# def get_db():

#     return mysql.connector.connect(
#         **DB_CONFIG
#     )


# def execute_sql(sql: str):

#     try:

#         conn = get_db()

#         cursor = conn.cursor(
#             dictionary=True
#         )

#         cursor.execute(sql)

#         rows = cursor.fetchall()

#         cursor.close()
#         conn.close()

#         return {
#             "success": True,
#             "count": len(rows),
#             "rows": rows
#         }

#     except Exception as e:

#         return {
#             "success": False,
#             "error": str(e)
#         }


# if __name__ == "__main__":

#     test_sql = """
#     SELECT *
#     FROM students
#     LIMIT 5
#     """

#     result = execute_sql(
#         test_sql
#     )

#     print(result)
# agents/sql_executor.py

# # agents/sql_executor.py

# import mysql.connector

# from config.database import (
#     DB_CONFIG
# )


# def get_db():

#     return mysql.connector.connect(
#         **DB_CONFIG
#     )


# def execute_sql(sql: str):

#     try:

#         conn = get_db()

#         cursor = conn.cursor(
#             dictionary=True
#         )

#         cursor.execute(sql)

#         rows = cursor.fetchall()

#         cursor.close()
#         conn.close()

#         return {
#             "success": True,
#             "count": len(rows),
#             "rows": rows
#         }

#     except Exception as e:

#         return {
#             "success": False,
#             "error": str(e)
#         }


# if __name__ == "__main__":

#     test_sql = """
#     SELECT *
#     FROM students
#     LIMIT 5
#     """

#     result = execute_sql(
#         test_sql
#     )

#     print(result)
# agents/sql_executor.py

# import re
# import time
# import traceback
# from mysql.connector.pooling import MySQLConnectionPool
# from config.database import DB_CONFIG

# # =============================================
# # CONNECTION POOL
# # =============================================
# _pool = None

# def get_db():
#     global _pool
#     if _pool is None:
#         _pool = MySQLConnectionPool(
#             pool_name="nl2sql_pool",
#             pool_reset_session=True,
#             **DB_CONFIG
#         )
#     return _pool.get_connection()

# # Hard row cap
# MAX_ROWS = 500


# def execute_sql(sql: str):

#     conn = None
#     cursor = None

#     try:
#         # =====================================
#         # Execution time start
#         # =====================================
#         start_time = time.time()

#         # =====================================
#         # Safety: enforce LIMIT if missing
#         # =====================================
#         if not re.search(r'\bLIMIT\b', sql, re.IGNORECASE):
#             sql = sql.rstrip(";").rstrip() + f" LIMIT {MAX_ROWS}"

#         conn = get_db()
#         cursor = conn.cursor(dictionary=True)

#         # =====================================
#         # Query execution timeout (10s)
#         # =====================================
#         cursor.execute("SET SESSION MAX_EXECUTION_TIME=10000")
#         cursor.execute(sql)

#         # =====================================
#         # Fetch results — fetchmany avoids loading
#         # the full result set into memory for large tables
#         # =====================================
#         rows = cursor.fetchmany(MAX_ROWS)

#         # Defensive cap
#         if len(rows) > MAX_ROWS:
#             rows = rows[:MAX_ROWS]

#         # Serialize non-JSON types
#         rows = _serialize_rows(rows)

#         # =====================================
#         # Execution time end
#         # =====================================
#         execution_time = round(time.time() - start_time, 3)

#         return {
#             "success": True,
#             "count": len(rows),
#             "rows": rows,
#             "execution_time": execution_time
#         }

#     except Exception as e:
#         import logging
#         logging.error(f"execute_sql failed on query: {sql} | Error: {e}")
#         print(traceback.format_exc())

#         return {
#             "success": False,
#             "error": "I encountered an issue retrieving that data. Please try rephrasing your question.",
#             "internal_error": str(e),
#             "rows": [],
#             "execution_time": None
#         }

#     finally:
#         # =====================================
#         # SAFE CLEANUP (prevents connection leak)
#         # =====================================
#         if cursor:
#             cursor.close()

#         if conn:
#             conn.close()


# def _serialize_rows(rows):
#     """
#     Convert MySQL types (Decimal, date, datetime)
#     into JSON-safe values.
#     """

#     import decimal
#     import datetime

#     serialized = []

#     for row in rows:

#         clean = {}

#         for k, v in row.items():

#             if isinstance(v, decimal.Decimal):
#                 clean[k] = float(v)

#             elif isinstance(v, (datetime.date, datetime.datetime)):
#                 clean[k] = str(v)

#             else:
#                 clean[k] = v

#         serialized.append(clean)

#     return serialized


# # =============================================
# # TEST
# # =============================================
# if __name__ == "__main__":

#     result = execute_sql(
#         "SELECT student_id, name FROM students LIMIT 5"
#     )

#     print(result)
import re
from agents.data_quality_checker import check_data_quality
import time
import traceback
import mysql.connector
from config.database import DB_CONFIG

# =============================================
# CONNECTION (NO POOL - FIXED)
# =============================================

def get_db():
    return mysql.connector.connect(
        host=DB_CONFIG["host"],
        port=DB_CONFIG["port"],
        user=DB_CONFIG["user"],
        password=DB_CONFIG["password"],
        database=DB_CONFIG["database"],
        connection_timeout=30,
        autocommit=True,
        use_pure=True
    )

# Hard row cap
MAX_ROWS = 500


def execute_sql(sql: str):

    conn = None
    cursor = None

    try:
        start_time = time.time()

        # =====================================
        # Safety: enforce LIMIT if missing
        # =====================================
        if not re.search(r'\bLIMIT\b', sql, re.IGNORECASE):
            sql = sql.rstrip(";").rstrip() + f" LIMIT {MAX_ROWS}"

        conn = get_db()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SET SESSION MAX_EXECUTION_TIME=10000")
        cursor.execute(sql)

        rows = cursor.fetchmany(MAX_ROWS)

        if len(rows) > MAX_ROWS:
            rows = rows[:MAX_ROWS]

        rows = _serialize_rows(rows)

        execution_time = round(time.time() - start_time, 3)

        return {
            "success": True,
            "count": len(rows),
            "rows": rows,
            "execution_time": execution_time,
            "data_quality": check_data_quality(rows)
        }

    except Exception as e:
        import logging
        logging.error(f"execute_sql failed on query: {sql} | Error: {e}")
        print(traceback.format_exc())

        return {
            "success": False,
            "error": "I encountered an issue retrieving that data. Please try rephrasing your question.",
            "internal_error": str(e),
            "rows": [],
            "execution_time": None
        }

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def _serialize_rows(rows):

    import decimal
    import datetime

    serialized = []

    for row in rows:
        clean = {}

        for k, v in row.items():

            if isinstance(v, decimal.Decimal):
                clean[k] = float(v)

            elif isinstance(v, (datetime.date, datetime.datetime)):
                clean[k] = str(v)

            else:
                clean[k] = v

        serialized.append(clean)

    return serialized


# =============================================
# TEST
# =============================================
if __name__ == "__main__":

    result = execute_sql(
        "SELECT student_id, name FROM students LIMIT 5"
    )

    print(result)