import os
import json
import logging

from app import app
from knowledge import vector_store
from workflows.main_workflow import run_query

os.environ["ADMIN_API_KEY"] = "test-secret"
HEADERS = {"ADMIN_API_KEY": "test-secret"}

def run_ingestion_and_test():
    client = app.test_client()
    
    pdfs = [
        "Semester-Rules-Regulations-BS-Programs-UOH.pdf",
        "disciplinary-rules.pdf",
        "medical-policy-2021.pdf",
        "rocedure-Steps-Affiliation.pdf",  # as typed by user
        "semester-rules.pdf"
    ]
    
    total_chunk_count = 0
    
    print("\n" + "="*80)
    print("PHASE 5: INGESTION OF ALL 5 PDFs")
    print("="*80)
    
    for pdf in pdfs:
        print(f"\n--- Ingesting: {pdf} ---")
        path = f"policies/{pdf}"
        if not os.path.exists(path):
            print(f"ERROR: File not found: {path}")
            continue
            
        with open(path, "rb") as f:
            res = client.post("/admin/policy/upload", data={"file": (f, pdf)}, headers=HEADERS)
            
        if res.status_code != 200:
            print(f"FAILED TO UPLOAD. Status: {res.status_code}")
            print(res.get_json())
            continue
            
        data = res.get_json()
        doc_id = data["document_id"]
        chunks = data["chunk_count"]
        total_chunk_count += chunks
        print(f"Success! Document ID: {doc_id}")
        print(f"Chunk Count: {chunks}")
        
        # Get the first 5 chunks to show the section headings
        col_data = vector_store.collection.get(where={"document_id": doc_id}, limit=5)
        headings = [meta.get("section_heading", "None") for meta in col_data.get("metadatas", [])]
        print("First 5 section headings:")
        for i, h in enumerate(headings, 1):
            print(f"  {i}. {h}")

    print("\n" + "="*80)
    print("VERIFICATION: REGISTRY & CHROMADB SYNC")
    print("="*80)
    
    res = client.get("/admin/policy/list", headers=HEADERS)
    print("\nGET /admin/policy/list:")
    print(json.dumps(res.get_json(), indent=2))
    
    stats = vector_store.get_collection_stats()
    print(f"\nvector_store.get_collection_stats() -> {stats['chunk_count']} chunks")
    print(f"Sum of uploaded chunk counts -> {total_chunk_count} chunks")
    
    if stats['chunk_count'] == total_chunk_count:
        print("SYNC STATUS: MATCH")
    else:
        print("SYNC STATUS: MISMATCH")

    print("\n" + "="*80)
    print("END TO END QUERY TESTING")
    print("="*80)

    # Disable logging to keep the output clean
    logging.getLogger("main_workflow").setLevel(logging.CRITICAL)
    logging.getLogger("sql_workflow").setLevel(logging.CRITICAL)
    logging.getLogger("rag_agent").setLevel(logging.CRITICAL)
    logging.getLogger("supervisor").setLevel(logging.CRITICAL)

    queries = [
        ("Semester Rules", "what are the rules for promotion to the next semester?"),
        ("Disciplinary", "what happens if a student is caught cheating in an exam?"),
        ("Medical Leave", "how long can I be on medical leave?"),
        ("Affiliation", "what are the procedure steps for affiliation of a new college?"),
        ("Out of Scope", "what is the recipe for a chocolate cake?")
    ]
    
    for label, q in queries:
        print(f"\n--- TEST: {label} ---")
        print(f"Q: {q!r}")
        result = run_query(q)
        print(json.dumps(result, indent=2))

if __name__ == "__main__":
    run_ingestion_and_test()
