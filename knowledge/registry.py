import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "policy_registry.db")

def _get_conn():
    return sqlite3.connect(DB_PATH)

def init_db():
    with _get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                document_id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                upload_date TEXT NOT NULL,
                chunk_count INTEGER NOT NULL,
                status TEXT DEFAULT 'active'
            )
        """)
        
# Initialize DB upon module import
init_db()

def add_document(document_id: str, filename: str, chunk_count: int):
    upload_date = datetime.utcnow().isoformat()
    with _get_conn() as conn:
        conn.execute(
            "INSERT INTO documents (document_id, filename, upload_date, chunk_count) VALUES (?, ?, ?, ?)",
            (document_id, filename, upload_date, chunk_count)
        )

def get_document(document_id: str) -> dict | None:
    with _get_conn() as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute("SELECT * FROM documents WHERE document_id = ?", (document_id,))
        row = cur.fetchone()
        return dict(row) if row else None

def delete_document(document_id: str):
    with _get_conn() as conn:
        conn.execute("DELETE FROM documents WHERE document_id = ?", (document_id,))

def update_document(document_id: str, chunk_count: int):
    upload_date = datetime.utcnow().isoformat()
    with _get_conn() as conn:
        conn.execute(
            "UPDATE documents SET chunk_count = ?, upload_date = ? WHERE document_id = ?",
            (chunk_count, upload_date, document_id)
        )

def list_documents() -> list[dict]:
    with _get_conn() as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute("SELECT * FROM documents ORDER BY upload_date DESC")
        return [dict(row) for row in cur.fetchall()]
