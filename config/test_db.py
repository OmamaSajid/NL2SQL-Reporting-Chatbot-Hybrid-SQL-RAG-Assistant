import mysql.connector

try:
    conn = mysql.connector.connect(
        host="121.52.149.153",
        port=23306,
        user="adminbot",
        password="Bot@995uoh!",
        database="uohchatbot",
        connection_timeout=30
    )

    print("Connected Successfully!")

    cur = conn.cursor()
    cur.execute("SELECT DATABASE()")
    print(cur.fetchone())

except Exception as e:
    print("ERROR:", e)